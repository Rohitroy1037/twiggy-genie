import json

from app.services.genie_agent import (
    is_menu_recommendation_request,
    is_menu_dish_allowed_for_profile,
    build_verified_menu_reply,
    build_safe_failure_reply,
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
