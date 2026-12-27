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
