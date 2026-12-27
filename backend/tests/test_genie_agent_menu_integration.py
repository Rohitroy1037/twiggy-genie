import asyncio
import json
from contextlib import asynccontextmanager
from types import SimpleNamespace

import app.services.genie_agent as genie_agent


class FakeGroqClient:
    def __init__(self):
        self.call_count = 0
        self.closed = False
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create)
        )

    async def create(self, **kwargs):
        self.call_count += 1

        if self.call_count == 1:
            tool_call = {
                "id": "call_menu_1",
                "type": "function",
                "function": {
                    "name": "get_menu",
                    "arguments": "{}",
                },
            }

            message = SimpleNamespace(
                role="assistant",
                content=None,
                tool_calls=[
                    SimpleNamespace(
                        id=tool_call["id"],
                        function=SimpleNamespace(
                            name="get_menu",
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
        else:
            message = SimpleNamespace(
                role="assistant",
                content="Here are some dishes for you.",
                tool_calls=None,
                model_dump=lambda exclude_none=True: {
                    "role": "assistant",
                    "content": "Here are some dishes for you.",
                },
            )

        return SimpleNamespace(
            choices=[SimpleNamespace(message=message)],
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
        return SimpleNamespace(
            tools=[
                SimpleNamespace(
                    name="get_menu",
                    description="Retrieve restaurant menu",
                    inputSchema={
                        "type": "object",
                        "properties": {},
                    },
                )
            ]
        )

    async def call_tool(self, name, arguments):
        assert name == "get_menu"

        menu = {
            "restaurant": {
                "id": "R001",
                "name": "Test Chinese Restaurant",
            },
            "dishes": [
                {
                    "id": "PANEER_RICE",
                    "name": "Paneer Rice",
                    "price": 200,
                    "rating": 4.2,
                    "veg_type": "veg",
                    "allergens": ["dairy", "wheat"],
                },
                {
                    "id": "SOY_NOODLES",
                    "name": "Soy Noodles",
                    "price": 180,
                    "rating": 4.3,
                    "veg_type": "veg",
                    "allergens": ["soy", "wheat"],
                },
            ],
        }

        return SimpleNamespace(
            isError=False,
            payload=json.dumps(menu),
        )


def test_agent_recommends_only_verified_allergen_compatible_dishes(
    monkeypatch,
):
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
    monkeypatch.setattr(
        genie_agent,
        "resolve_tools",
        lambda *args: {"get_menu"},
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

    assert "Paneer Rice" in reply
    assert "Soy Noodles" not in reply
    assert "cross-contamination" in reply.lower()
    assert fake_groq.call_count == 2
    assert fake_groq.closed is True
