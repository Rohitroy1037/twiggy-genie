import json
import asyncio
import app.services.genie_agent as genie_agent
from types import SimpleNamespace

from app.services.genie_agent import (
    is_menu_recommendation_request,
    is_menu_dish_allowed_for_profile,
    build_verified_menu_reply,
    build_safe_failure_reply,
    create_completion_with_fallback,
)


PROFILE = {
    "diet": "veg",
    "allergens": ["soy"],
    "city": "Chennai",
}


def make_dish(name, allergens, veg_type="veg"):
    return {
        "id": name.upper().replace(" ", "_"),
        "name": name,
        "price": 200,
        "rating": 4.2,
        "veg_type": veg_type,
        "allergens": allergens,
    }


def make_tool_messages(*dishes):
    return [
        {
            "role": "assistant",
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {
                        "name": "get_menu",
                        "arguments": "{}",
                    },
                }
            ],
        },
        {
            "role": "tool",
            "tool_call_id": "call_1",
            "content": json.dumps({
                "restaurant": {
                    "id": "R001",
                    "name": "Test Chinese Restaurant",
                },
                "dishes": list(dishes),
            }),
        },
    ]


def test_chinese_food_is_detected_as_menu_request():
    assert is_menu_recommendation_request(
        "chinese food, I am allergic to soy"
    )


def test_soy_allergen_dish_is_rejected():
    dish = make_dish("Soy Noodles", ["soy", "wheat"])

    assert not is_menu_dish_allowed_for_profile(dish, PROFILE)


def test_safe_vegetarian_dish_is_allowed():
    dish = make_dish("Paneer Rice", ["dairy", "wheat"])

    assert is_menu_dish_allowed_for_profile(dish, PROFILE)


def test_missing_allergen_information_is_rejected():
    dish = make_dish("Unknown Noodles", [])

    assert not is_menu_dish_allowed_for_profile(dish, PROFILE)


def test_verified_reply_excludes_unsafe_dishes():
    safe_dish = make_dish("Paneer Rice", ["dairy", "wheat"])
    unsafe_dish = make_dish("Soy Noodles", ["soy", "wheat"])

    reply = build_verified_menu_reply(
        make_tool_messages(safe_dish, unsafe_dish),
        PROFILE,
    )

    assert "Paneer Rice" in reply
    assert "Soy Noodles" not in reply
    assert "soy" in reply.lower()


def test_no_verified_dishes_produces_safe_message():
    unsafe_dish = make_dish("Soy Noodles", ["soy", "wheat"])

    reply = build_verified_menu_reply(
        make_tool_messages(unsafe_dish),
        PROFILE,
    )

    assert "Soy Noodles" not in reply
    assert "No verified dishes" in reply


def test_safe_failure_reply_mentions_saved_allergy():
    reply = build_safe_failure_reply(PROFILE)

    assert "soy" in reply.lower()
    assert "won't recommend" in reply.lower()


def test_non_menu_request_is_not_classified_as_menu():
    assert not is_menu_recommendation_request("track my order")

def test_invalid_allergen_information_is_rejected():
    dish = make_dish("Unknown Dish", allergens=None)
    dish["allergens"] = None

    assert not is_menu_dish_allowed_for_profile(dish, PROFILE)



class FakeRateLimitError(Exception):
    status_code = 429

    def __init__(self, retry_after="30"):
        super().__init__(f"rate limit; retry in {retry_after}")
        self.response = SimpleNamespace(
            status_code=429,
            headers={"retry-after": retry_after},
        )


class FakeCompletionClient:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.models = []
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create)
        )

    async def create(self, **kwargs):
        self.models.append(kwargs["model"])
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def test_groq_model_fallback_uses_next_model_after_429(monkeypatch):
    monkeypatch.setattr(genie_agent, "MODEL_NAME", "primary-model")
    monkeypatch.setattr(
        genie_agent,
        "MODEL_FALLBACKS",
        ["backup-model", "third-model"],
    )
    monkeypatch.setattr(genie_agent, "_MODEL_COOLDOWNS", {})
    monkeypatch.setattr(genie_agent, "_MODEL_RATE_LIMIT_ERRORS", {})

    expected = object()
    client = FakeCompletionClient([
        FakeRateLimitError("30"),
        expected,
    ])

    result = asyncio.run(
        create_completion_with_fallback(
            client,
            {"messages": [{"role": "user", "content": "hello"}]},
        )
    )

    assert result is expected
    assert client.models == ["primary-model", "backup-model"]
    assert "primary-model" in genie_agent._MODEL_COOLDOWNS


def test_groq_fallback_does_not_retry_non_rate_limit_errors(monkeypatch):
    monkeypatch.setattr(genie_agent, "MODEL_NAME", "primary-model")
    monkeypatch.setattr(genie_agent, "MODEL_FALLBACKS", ["backup-model"])
    monkeypatch.setattr(genie_agent, "_MODEL_COOLDOWNS", {})
    monkeypatch.setattr(genie_agent, "_MODEL_RATE_LIMIT_ERRORS", {})

    client = FakeCompletionClient([ValueError("invalid request")])

    try:
        asyncio.run(
            create_completion_with_fallback(
                client,
                {"messages": [{"role": "user", "content": "hello"}]},
            )
        )
        assert False, "Expected the original non-rate-limit error."
    except ValueError as error:
        assert str(error) == "invalid request"

    assert client.models == ["primary-model"]



def test_groq_retry_window_parser_handles_minutes_and_seconds():
    error = FakeRateLimitError("14m24s")

    assert genie_agent._rate_limit_retry_seconds(error) == 864
