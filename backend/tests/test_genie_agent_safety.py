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



def _menu_history_for_cart_test():
    large = {
        "id": "dish-large-001",
        "name": "Butter Chicken (Large)",
        "price": 272,
        "rating": 3.3,
        "veg_type": "nonveg",
        "allergens": ["dairy"],
    }
    regular = {
        "id": "dish-regular-001",
        "name": "Butter Chicken",
        "price": 341,
        "rating": 4.1,
        "veg_type": "nonveg",
        "allergens": ["dairy"],
    }
    return [
        {"role": "user", "content": "show me dishes near by me"},
        {
            "role": "assistant",
            "tool_calls": [{
                "id": "menu-call",
                "type": "function",
                "function": {
                    "name": "get_menu",
                    "arguments": json.dumps({"restaurant_id": "tadka-73"}),
                },
            }],
        },
        {
            "role": "tool",
            "tool_call_id": "menu-call",
            "content": json.dumps({
                "restaurant": {"id": "tadka-73", "name": "Tadka Cafe 73"},
                "dishes": [large, regular],
            }),
        },
        {"role": "user", "content": "i want butter chicken large"},
    ]


def test_add_to_cart_followup_resolves_large_variant_from_verified_menu():
    match = genie_agent.find_historical_menu_dish(
        "from tadka cafe 73 order for me butter chicken",
        _menu_history_for_cart_test(),
    )

    assert match["status"] == "matched"
    assert match["restaurant"]["name"] == "Tadka Cafe 73"
    assert match["dish"]["id"] == "dish-large-001"


def test_add_to_cart_followup_requires_explicit_add_or_order_intent():
    assert genie_agent.is_explicit_add_to_cart_intent("add butter chicken")
    assert genie_agent.is_explicit_add_to_cart_intent(
        "from tadka cafe 73 order for me butter chicken"
    )
    assert not genie_agent.is_explicit_add_to_cart_intent(
        "i want butter chicken large"
    )


def test_add_to_cart_tool_selection_includes_order_for_me():
    selected = genie_agent.resolve_tools(
        "from tadka cafe 73 order for me butter chicken",
        _menu_history_for_cart_test(),
    )

    assert "add_to_cart" in selected
    assert "view_cart" in selected



def test_large_variant_selection_uses_verified_menu_and_asks_before_cart():
    history = _menu_history_for_cart_test()[:-1]
    reply = genie_agent.build_historical_dish_selection_reply(
        "i want butter chicken large",
        history,
    )

    assert "Butter Chicken (Large)" in reply
    assert "Tadka Cafe 73" in reply
    assert "₹272" in reply
    assert "Would you like me to add" in reply
    assert "No item has been added" in reply


def test_large_variant_does_not_silently_match_regular_dish():
    history = _menu_history_for_cart_test()[:-1]
    match = genie_agent.find_historical_menu_dish(
        "i want butter chicken large",
        history,
    )

    assert match["status"] == "matched"
    assert match["dish"]["name"] == "Butter Chicken (Large)"


def test_unrequested_regular_variant_is_not_selected_for_large_request():
    history = _menu_history_for_cart_test()[:-1]
    history[2]["content"] = json.dumps({
        "restaurant": {"id": "tadka-73", "name": "Tadka Cafe 73"},
        "dishes": [{
            "id": "dish-regular-001",
            "name": "Butter Chicken",
            "price": 341,
            "veg_type": "nonveg",
            "allergens": ["dairy"],
        }],
    })

    match = genie_agent.find_historical_menu_dish(
        "i want butter chicken large",
        history,
    )

    assert match["status"] == "not_found"


def test_identical_duplicate_menu_rows_collapse_to_one_cart_item():
    history = _menu_history_for_cart_test()
    history[2]["content"] = json.dumps({
        "restaurant": {"id": "dosa-21", "name": "Dosa Cafe 21"},
        "dishes": [
            {
                "id": "vada-pav-special-1",
                "name": "Vada Pav (Special)",
                "price": 138,
                "rating": 4.4,
                "veg_type": "veg",
                "allergens": ["gluten", "peanut"],
            },
            {
                "id": "vada-pav-special-2",
                "name": "Vada Pav (Special)",
                "price": 138,
                "rating": 3.9,
                "veg_type": "veg",
                "allergens": ["gluten", "peanut"],
            },
        ],
    })

    match = genie_agent.find_historical_menu_dish(
        "add Vada Pav (Special) at Dosa Cafe 21",
        history,
    )

    assert match["status"] == "matched"
    assert match["dish"]["id"] == "vada-pav-special-1"
    assert match["dish"]["rating"] == 4.4


def test_same_name_and_price_but_different_allergens_stays_ambiguous():
    history = _menu_history_for_cart_test()
    history[2]["content"] = json.dumps({
        "restaurant": {"id": "dosa-21", "name": "Dosa Cafe 21"},
        "dishes": [
            {
                "id": "vada-pav-special-1",
                "name": "Vada Pav (Special)",
                "price": 138,
                "rating": 4.4,
                "veg_type": "veg",
                "allergens": ["gluten", "peanut"],
            },
            {
                "id": "vada-pav-special-2",
                "name": "Vada Pav (Special)",
                "price": 138,
                "rating": 3.9,
                "veg_type": "veg",
                "allergens": ["gluten"],
            },
        ],
    })

    match = genie_agent.find_historical_menu_dish(
        "add Vada Pav (Special) at Dosa Cafe 21",
        history,
    )

    assert match["status"] == "ambiguous"
    assert {tuple(option["allergens"]) for option in match["options"]} == {
        ("gluten", "peanut"),
        ("gluten",),
    }


def test_prompt_compaction_preserves_system_and_latest_user_message():
    history = [
        {"role": "system", "content": "SYSTEM RULES MUST STAY"},
        {"role": "user", "content": "old request"},
        {"role": "tool", "tool_call_id": "old", "content": "x" * 5000},
        {"role": "assistant", "content": "old response"},
        {"role": "user", "content": "preview my order"},
    ]

    compacted = genie_agent.compact_messages_for_model(
        history,
        max_chars=2500,
    )

    assert compacted[0]["role"] == "system"
    assert compacted[0]["content"] == "SYSTEM RULES MUST STAY"
    assert compacted[-1]["role"] == "user"
    assert compacted[-1]["content"] == "preview my order"
    assert sum(len(str(item.get("content") or "")) for item in compacted) < 3000


def test_prompt_compaction_keeps_recent_tool_call_and_result_order():
    history = [
        {"role": "system", "content": "rules"},
        {"role": "user", "content": "old"},
        {"role": "assistant", "tool_calls": [{"id": "c1"}]},
        {"role": "tool", "tool_call_id": "c1", "content": "x" * 4000},
        {"role": "user", "content": "preview my order"},
    ]

    compacted = genie_agent.compact_messages_for_model(
        history,
        max_chars=2500,
    )
    roles = [item["role"] for item in compacted]
    assert roles.index("assistant") < roles.index("tool")
    assert compacted[-1]["content"] == "preview my order"


def test_exact_price_disambiguates_same_dish_variant_at_same_restaurant():
    history = _menu_history_for_cart_test()
    history[2]["content"] = json.dumps({
        "restaurant": {"id": "chaat-1", "name": "Chaat Hub 1"},
        "dishes": [
            {
                "id": "lemon-special-286",
                "name": "Lemon Rice (Special)",
                "price": 286,
                "rating": 4.5,
                "veg_type": "veg",
                "allergens": ["peanut"],
            },
            {
                "id": "lemon-special-343",
                "name": "Lemon Rice (Special)",
                "price": 343,
                "rating": 3.4,
                "veg_type": "veg",
                "allergens": ["peanut"],
            },
        ],
    })

    match = genie_agent.find_historical_menu_dish(
        "add Lemon Rice (Special) at Chaat Hub 1 (₹343)",
        history,
    )

    assert match["status"] == "matched"
    assert match["dish"]["id"] == "lemon-special-343"
    assert match["dish"]["price"] == 343


def test_same_dish_variant_without_price_remains_ambiguous():
    history = _menu_history_for_cart_test()
    history[2]["content"] = json.dumps({
        "restaurant": {"id": "chaat-1", "name": "Chaat Hub 1"},
        "dishes": [
            {
                "id": "lemon-special-286",
                "name": "Lemon Rice (Special)",
                "price": 286,
                "rating": 4.5,
                "veg_type": "veg",
                "allergens": ["peanut"],
            },
            {
                "id": "lemon-special-343",
                "name": "Lemon Rice (Special)",
                "price": 343,
                "rating": 3.4,
                "veg_type": "veg",
                "allergens": ["peanut"],
            },
        ],
    })

    match = genie_agent.find_historical_menu_dish(
        "add Lemon Rice (Special) at Chaat Hub 1",
        history,
    )

    assert match["status"] == "ambiguous"


def test_price_parser_accepts_currency_formatted_menu_prices():
    assert genie_agent._parse_price_amount("₹343") == 343.0
    assert genie_agent._parse_price_amount("Rs. 1,234.50") == 1234.50
    assert genie_agent._parse_price_amount(286) == 286.0


def test_exact_price_disambiguation_accepts_currency_formatted_menu_price():
    history = _menu_history_for_cart_test()
    history[2]["content"] = json.dumps({
        "restaurant": {"id": "chaat-1", "name": "Chaat Hub 1"},
        "dishes": [
            {
                "id": "lemon-special-286",
                "name": "Lemon Rice (Special)",
                "price": "₹286",
                "rating": 4.5,
                "veg_type": "veg",
                "allergens": ["peanut"],
            },
            {
                "id": "lemon-special-343",
                "name": "Lemon Rice (Special)",
                "price": "₹343",
                "rating": 3.4,
                "veg_type": "veg",
                "allergens": ["peanut"],
            },
        ],
    })

    match = genie_agent.find_historical_menu_dish(
        "add Lemon Rice (Special) at Chaat Hub 1 (₹343)",
        history,
    )

    assert match["status"] == "matched"
    assert match["dish"]["id"] == "lemon-special-343"
