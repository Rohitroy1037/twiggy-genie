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



def test_agent_inspects_discovered_restaurants_when_model_skips_menus(
    monkeypatch,
):
    searched = [{
        "id": "R101",
        "name": "Verified Restaurant One",
    }, {
        "id": "R102",
        "name": "Verified Restaurant Two",
    }]
    called_restaurants = []

    class SearchOnlySession:
        async def call_tool(self, name, arguments):
            assert name == "get_menu"
            called_restaurants.append(arguments["restaurant_id"])
            restaurant_id = arguments["restaurant_id"]
            return SimpleNamespace(
                isError=False,
                payload=json.dumps({
                    "restaurant": {
                        "id": restaurant_id,
                        "name": f"Restaurant {restaurant_id}",
                    },
                    "dishes": [{
                        "id": f"DISH_{restaurant_id}",
                        "restaurant_id": restaurant_id,
                        "name": f"Verified Dish {restaurant_id}",
                        "price": 120,
                        "rating": 4.5,
                        "veg_type": "veg",
                        "allergens": ["dairy"],
                    }],
                }),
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

    search_call_id = "search_call_1"
    messages = [
        {
            "role": "user",
            "content": "recommend vegetarian dinner",
        },
        {
            "role": "assistant",
            "tool_calls": [{
                "id": search_call_id,
                "type": "function",
                "function": {
                    "name": "search_restaurants",
                    "arguments": "{}",
                },
            }],
        },
        {
            "role": "tool",
            "tool_call_id": search_call_id,
            "content": json.dumps({"restaurants": searched}),
        },
    ]

    asyncio.run(
        genie_agent.inspect_unchecked_restaurant_menus(
            SearchOnlySession(),
            messages,
            0,
            "recommend vegetarian dinner",
            {"search_restaurants", "get_menu"},
        )
    )

    assert called_restaurants == ["R101", "R102"]
    menu_messages = [
        message for message in messages
        if message.get("role") == "tool"
        and message.get("tool_call_id") != search_call_id
    ]
    assert len(menu_messages) == 2
    assert all(
        json.loads(message["content"]).get("restaurant")
        for message in menu_messages
    )



def test_direct_dish_terms_enable_menu_and_restaurant_tools():
    for request in (
        "prawn curry",
        "fish fry",
        "mutton kebab",
        "chicken biryani for two",
    ):
        selected = genie_agent.select_tools(request)
        assert "search_restaurants" in selected
        assert "get_menu" in selected


def test_agent_fails_closed_when_groq_emits_a_disallowed_tool_call(
    monkeypatch,
):
    class InvalidToolCallGroqClient:
        def __init__(self):
            self.closed = False
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(create=self.create)
            )

        async def create(self, **kwargs):
            raise RuntimeError(
                "Tool call validation failed: attempted to call tool "
                "'add_to_cart' which was not in request.tools "
                "(tool_use_failed)"
            )

        async def close(self):
            self.closed = True

    fake_groq = InvalidToolCallGroqClient()

    monkeypatch.setattr(genie_agent, "GROQ_API_KEY", "fake-test-key")
    monkeypatch.setattr(genie_agent, "AsyncGroq", lambda **kwargs: fake_groq)
    monkeypatch.setattr(
        genie_agent,
        "resolve_tools",
        lambda *args: {"get_menu", "search_restaurants"},
    )

    @asynccontextmanager
    async def fake_streamablehttp_client(*args, **kwargs):
        yield (None, None, None)

    monkeypatch.setattr(
        genie_agent,
        "streamablehttp_client",
        fake_streamablehttp_client,
    )

    class EmptyMCPSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def initialize(self):
            pass

        async def list_tools(self):
            return SimpleNamespace(tools=[])

    monkeypatch.setattr(
        genie_agent,
        "ClientSession",
        lambda *args, **kwargs: EmptyMCPSession(),
    )

    result = asyncio.run(
        genie_agent.run_genie_agent(
            user_message="recommend vegetarian dinner",
            jwt_token="fake-test-token",
            history=[],
            user_profile={"diet": "veg", "allergens": [], "city": "Chennai"},
        )
    )

    assert result["reply"]
    assert "not in request.tools" not in result["reply"]
    assert all(
        call.get("function", {}).get("name") != "add_to_cart"
        for message in result["history"]
        for call in message.get("tool_calls", [])
    )
    assert fake_groq.closed is True
