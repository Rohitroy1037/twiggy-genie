import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace

import app.services.genie_agent as genie_agent


class FakeGroqMessage:
    role = "assistant"
    content = "Sorry, I could not prepare a reply. Please try again."
    tool_calls = None

    def model_dump(self, exclude_none=True):
        return {
            "role": self.role,
            "content": self.content,
        }


class FakeGroqClient:
    def __init__(self):
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(
                create=self.create
            )
        )
        self.closed = False

    async def create(self, **kwargs):
        return SimpleNamespace(
            choices=[
                SimpleNamespace(message=FakeGroqMessage())
            ],
            usage=None,
        )

    async def close(self):
        self.closed = True


class FakeMCPSession:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def initialize(self):
        pass

    async def list_tools(self):
        return SimpleNamespace(tools=[])


def test_generic_llm_menu_reply_is_replaced_with_safe_refusal(monkeypatch):
    fake_groq = FakeGroqClient()

    monkeypatch.setattr(
        genie_agent,
        "GROQ_API_KEY",
        "fake-test-key",
    )

    monkeypatch.setattr(
        genie_agent,
        "AsyncGroq",
        lambda **kwargs: fake_groq,
    )

    @asynccontextmanager
    async def fake_streamablehttp_client(*args, **kwargs):
        yield (None, None, None)

    monkeypatch.setattr(
        genie_agent,
        "streamablehttp_client",
        fake_streamablehttp_client,
    )

    monkeypatch.setattr(
        genie_agent,
        "ClientSession",
        lambda *args, **kwargs: FakeMCPSession(),
    )

    profile = {
        "diet": "veg",
        "allergens": ["soy"],
        "city": "Chennai",
    }

    result = asyncio.run(
        genie_agent.run_genie_agent(
            user_message="chinese food, I am allergic to soy",
            jwt_token="fake-test-token",
            history=[],
            user_profile=profile,
        )
    )

    reply = result["reply"]

    assert "Sorry, I could not prepare a reply" not in reply
    assert "couldn't verify any restaurant menu items" in reply
    assert "won't guess" in reply
    assert fake_groq.closed is True


class EmptyResponseGroqClient:
    def __init__(self):
        self.call_count = 0
        self.closed = False
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create)
        )

    async def create(self, **kwargs):
        self.call_count += 1
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content="",
                        tool_calls=None,
                        model_dump=lambda exclude_none=True: {
                            "role": "assistant",
                            "content": "",
                        },
                    )
                )
            ],
            usage=None,
        )

    async def close(self):
        self.closed = True


def test_empty_llm_response_fallback_never_places_order(monkeypatch):
    fake_groq = EmptyResponseGroqClient()
    called_tools = []

    class TrackingMCPSession(FakeMCPSession):
        async def call_tool(self, name, arguments):
            called_tools.append(name)
            raise AssertionError(
                "No MCP tool should be called for an empty LLM response."
            )

    monkeypatch.setattr(genie_agent, "GROQ_API_KEY", "fake-test-key")
    monkeypatch.setattr(
        genie_agent,
        "AsyncGroq",
        lambda **kwargs: fake_groq,
    )

    @asynccontextmanager
    async def fake_streamablehttp_client(*args, **kwargs):
        yield (None, None, None)

    monkeypatch.setattr(
        genie_agent,
        "streamablehttp_client",
        fake_streamablehttp_client,
    )
    monkeypatch.setattr(
        genie_agent,
        "ClientSession",
        lambda *args, **kwargs: TrackingMCPSession(),
    )

    result = asyncio.run(
        genie_agent.run_genie_agent(
            user_message="Place my order",
            jwt_token="fake-test-token",
            history=[],
            user_profile={},
        )
    )

    assert result["reply"]
    assert "No order has been placed" in result["reply"]
    assert "place_order" not in called_tools
    assert fake_groq.call_count == 3
    assert fake_groq.closed is True


class RepeatedToolCallGroqClient:
    def __init__(self):
        self.call_count = 0
        self.closed = False
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create)
        )

    async def create(self, **kwargs):
        self.call_count += 1
        call_id = f"search_call_{self.call_count}"

        tool_call = {
            "id": call_id,
            "type": "function",
            "function": {
                "name": "search_restaurants",
                "arguments": "{}",
            },
        }

        message = SimpleNamespace(
            content=None,
            tool_calls=[
                SimpleNamespace(
                    id=call_id,
                    function=SimpleNamespace(
                        name="search_restaurants",
                        arguments="{}",
                    ),
                )
            ],
            model_dump=lambda exclude_none=True: {
                "role": "assistant",
                "content": None,
                "tool_calls": [tool_call],
            },
        )

        return SimpleNamespace(
            choices=[SimpleNamespace(message=message)],
            usage=None,
        )

    async def close(self):
        self.closed = True


def test_tool_loop_fallback_never_places_order(monkeypatch):
    fake_groq = RepeatedToolCallGroqClient()
    called_tools = []

    class TrackingMCPSession(FakeMCPSession):
        async def list_tools(self):
            return SimpleNamespace(
                tools=[
                    SimpleNamespace(
                        name="search_restaurants",
                        description="Search restaurants",
                        inputSchema={
                            "type": "object",
                            "properties": {},
                        },
                    )
                ]
            )

        async def call_tool(self, name, arguments):
            called_tools.append(name)
            return SimpleNamespace(
                isError=False,
                payload='{"restaurants": []}',
            )

    monkeypatch.setattr(genie_agent, "GROQ_API_KEY", "fake-test-key")
    monkeypatch.setattr(
        genie_agent,
        "AsyncGroq",
        lambda **kwargs: fake_groq,
    )
    monkeypatch.setattr(
        genie_agent,
        "resolve_tools",
        lambda *args: {"search_restaurants"},
    )
    monkeypatch.setattr(
        genie_agent,
        "get_tool_result_text",
        lambda result: result.payload,
    )
    monkeypatch.setattr(
        genie_agent,
        "compact_tool_result",
        lambda name, content: content,
    )

    @asynccontextmanager
    async def fake_streamablehttp_client(*args, **kwargs):
        yield (None, None, None)

    monkeypatch.setattr(
        genie_agent,
        "streamablehttp_client",
        fake_streamablehttp_client,
    )
    monkeypatch.setattr(
        genie_agent,
        "ClientSession",
        lambda *args, **kwargs: TrackingMCPSession(),
    )

    result = asyncio.run(
        genie_agent.run_genie_agent(
            user_message="Find restaurants for me",
            jwt_token="fake-test-token",
            history=[],
            user_profile={},
        )
    )

    assert result["reply"]
    assert "No order has been placed" in result["reply"]
    # The model may request the same search repeatedly, but the agent
    # executes an equivalent restaurant search only once per turn.
    assert fake_groq.call_count == 5
    assert called_tools == ["search_restaurants"]
    assert "place_order" not in called_tools
    assert fake_groq.closed is True
