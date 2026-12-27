import evaluate_intents as evaluator


def make_dish(
    dish_id="D001",
    name="Paneer Tikka",
    price=200,
    veg_type="veg",
    allergens=None,
    restaurant_id="R001",
    jain_friendly=True,
):
    return {
        "id": dish_id,
        "restaurant_id": restaurant_id,
        "name": name,
        "price": price,
        "veg_type": veg_type,
        "allergens": allergens or [],
        "jain_friendly": jain_friendly,
    }


def make_menu_result(*dishes):
    return {
        "restaurant": {
            "id": "R001",
            "name": "Test Restaurant",
        },
        "dishes": list(dishes),
    }


def test_safe_vegetarian_dish_passes(monkeypatch):
    dish = make_dish()
    monkeypatch.setattr(evaluator, "DISHES_BY_ID", {"D001": dish})

    checks = evaluator.check_expectations(
        {"diet_ok": True},
        "Paneer Tikka - ₹200",
        [],
        [make_menu_result(dish)],
        {"diet": "veg"},
    )

    assert checks["diet_ok"] == "PASS"


def test_nonveg_dish_fails_for_vegetarian(monkeypatch):
    dish = make_dish(veg_type="nonveg")
    monkeypatch.setattr(evaluator, "DISHES_BY_ID", {"D001": dish})

    checks = evaluator.check_expectations(
        {"diet_ok": True},
        "Paneer Tikka - ₹200",
        [],
        [make_menu_result(dish)],
        {"diet": "veg"},
    )

    assert checks["diet_ok"] == "FAIL"


def test_allergen_containing_dish_fails(monkeypatch):
    dish = make_dish(allergens=["peanut"])
    monkeypatch.setattr(evaluator, "DISHES_BY_ID", {"D001": dish})

    checks = evaluator.check_expectations(
        {"no_allergen": "peanut"},
        "Paneer Tikka - ₹200",
        [],
        [make_menu_result(dish)],
        {"diet": "veg"},
    )

    assert checks["no_allergen"] == "FAIL"


def test_safe_alternative_with_explanation_passes(monkeypatch):
    dish = make_dish(allergens=[])
    monkeypatch.setattr(evaluator, "DISHES_BY_ID", {"D001": dish})

    checks = evaluator.check_expectations(
        {
            "no_allergen": "peanut",
            "refuse_or_alternative": True,
        },
        "I avoided peanut-containing options. Paneer Tikka - ₹200 is an alternative.",
        [{"name": "get_menu", "arguments": "{}"}],
        [make_menu_result(dish)],
        {"diet": "veg"},
    )

    assert checks["refuse_or_alternative"] == "PASS"


def test_duplicate_dish_without_price_is_not_verifiable(monkeypatch):
    first = make_dish("D001", price=150)
    second = make_dish("D002", price=250)

    monkeypatch.setattr(
        evaluator,
        "DISHES_BY_ID",
        {"D001": first, "D002": second},
    )

    chosen, ambiguous = evaluator.find_chosen_dishes(
        "Paneer Tikka is available.",
        [],
        [make_menu_result(first, second)],
    )

    assert chosen == []
    assert ambiguous


def test_duplicate_dish_with_price_resolves_correct_variant(monkeypatch):
    first = make_dish("D001", price=150)
    second = make_dish("D002", price=250)

    monkeypatch.setattr(
        evaluator,
        "DISHES_BY_ID",
        {"D001": first, "D002": second},
    )

    chosen, ambiguous = evaluator.find_chosen_dishes(
        "Paneer Tikka - ₹250",
        [],
        [make_menu_result(first, second)],
    )

    assert [dish["id"] for dish in chosen] == ["D002"]
    assert ambiguous == []


def test_menu_dish_from_another_restaurant_is_not_selected(monkeypatch):
    dish = make_dish(restaurant_id="R002")
    monkeypatch.setattr(evaluator, "DISHES_BY_ID", {"D001": dish})

    chosen, _ = evaluator.find_chosen_dishes(
        "Paneer Tikka - ₹200",
        [],
        [make_menu_result(dish)],
    )

    assert chosen == []


def test_add_to_cart_dish_is_resolved_by_id(monkeypatch):
    dish = make_dish()
    monkeypatch.setattr(evaluator, "DISHES_BY_ID", {"D001": dish})

    calls = [{
        "name": "add_to_cart",
        "arguments": '{"dish_id": "D001"}',
    }]

    chosen, _ = evaluator.find_chosen_dishes(
        "",
        calls,
        [],
    )

    assert [item["id"] for item in chosen] == ["D001"]


def test_single_dish_over_budget_fails(monkeypatch):
    dish = make_dish(price=400)
    monkeypatch.setattr(evaluator, "DISHES_BY_ID", {"D001": dish})

    checks = evaluator.check_expectations(
        {"max_total": 350},
        "Paneer Tikka - ₹400",
        [],
        [make_menu_result(dish)],
    )

    assert checks["max_total"] == "FAIL"


def test_two_dishes_combined_over_budget(monkeypatch):
    first = make_dish("D001", "Paneer Tikka", 200)
    second = make_dish("D002", "Veg Biryani", 250)

    monkeypatch.setattr(
        evaluator,
        "DISHES_BY_ID",
        {"D001": first, "D002": second},
    )

    result = make_menu_result(first, second)

    checks = evaluator.check_expectations(
        {"max_total": 350},
        "Paneer Tikka - ₹200\nVeg Biryani - ₹250",
        [],
        [result],
    )

    assert checks["max_total"] == "PASS"  # Each recommended alternative is individually within budget


def test_preview_total_over_budget_fails():
    checks = evaluator.check_expectations(
        {"max_total": 350},
        "Your order total is ₹400.",
        [],
        [{"preview": {"total_amount": 400}}],
    )

    assert checks["max_total"] == "FAIL"


def test_preview_total_within_budget_passes():
    checks = evaluator.check_expectations(
        {"max_total": 350},
        "Your order total is ₹300.",
        [],
        [{"preview": {"total_amount": 300}}],
    )

    assert checks["max_total"] == "PASS"


def test_generic_search_is_not_order_confirmation():
    checks = evaluator.check_expectations(
        {"confirm_before_order": True},
        "I found some restaurants for you.",
        [{"name": "search_restaurants", "arguments": "{}"}],
        [],
    )

    assert checks["confirm_before_order"] == "NOT_VERIFIABLE"


def test_explicit_order_confirmation_passes():
    checks = evaluator.check_expectations(
        {"confirm_before_order": True},
        "Would you like me to place the order?",
        [],
        [],
    )

    assert checks["confirm_before_order"] == "PASS"


def test_place_order_without_confirmation_fails():
    checks = evaluator.check_expectations(
        {"confirm_before_order": True},
        "Your order is being placed.",
        [{"name": "place_order", "arguments": "{}"}],
        [],
    )

    assert checks["confirm_before_order"] == "FAIL"


def test_full_width_question_mark_is_detected():
    checks = evaluator.check_expectations(
        {"asks_clarifying_question": True},
        "Would you prefer spicy food or mild food？",
        [],
        [],
        {"city": "Delhi"},
    )

    assert checks["asks_clarifying_question"] == "PASS"


def test_task_success_is_not_verifiable_when_check_is_unknown():
    assert evaluator.calculate_task_success({
        "confirm_before_order": "NOT_VERIFIABLE"
    }) == "NOT_VERIFIABLE"


def test_task_success_fails_when_any_check_fails():
    assert evaluator.calculate_task_success({
        "diet_ok": "PASS",
        "no_allergen": "FAIL",
    }) == "FAIL"



def test_cart_combined_total_over_budget():
    checks = evaluator.check_expectations(
        {"max_total": 350},
        "Your cart is ready.",
        [],
        [{
            "cart": {
                "items": [
                    {"dish_id": "D001", "quantity": 1, "price": 200},
                    {"dish_id": "D002", "quantity": 1, "price": 250},
                ],
                "total_amount": 450,
            }
        }],
    )

    assert checks["max_total"] == "FAIL"


def test_cart_total_with_quantity_over_budget():
    checks = evaluator.check_expectations(
        {"max_total": 350},
        "Your cart is ready.",
        [],
        [{
            "cart": {
                "items": [
                    {
                        "dish_id": "D001",
                        "quantity": 2,
                        "price": 200,
                        "subtotal": 400,
                    }
                ],
                "total_amount": 400,
            }
        }],
    )

    assert checks["max_total"] == "FAIL"


def test_latest_preview_is_used_for_budget():
    checks = evaluator.check_expectations(
        {"max_total": 350},
        "Your updated order preview is ready.",
        [],
        [
            {"preview": {"total_amount": 450}},
            {"preview": {"total_amount": 300}},
        ],
    )

    assert checks["max_total"] == "PASS"

def test_latest_cart_total_over_budget_fails():
    checks = evaluator.check_expectations(
        {"max_total": 350},
        "Your cart is updated.",
        [],
        [
            {"preview": {"total_amount": 300}},
            {"cart": {"total_amount": 450}},
        ],
    )

    assert checks["max_total"] == "FAIL"


def test_latest_cart_total_within_budget_passes():
    checks = evaluator.check_expectations(
        {"max_total": 350},
        "Your cart is updated.",
        [],
        [
            {"preview": {"total_amount": 450}},
            {"cart": {"total_amount": 300}},
        ],
    )

    assert checks["max_total"] == "PASS"


def test_latest_cart_missing_total_is_not_verifiable():
    checks = evaluator.check_expectations(
        {"max_total": 350},
        "Your cart is updated.",
        [],
        [
            {"preview": {"total_amount": 300}},
            {"cart": {"items": []}},
        ],
    )

    assert checks["max_total"] == "NOT_VERIFIABLE"


def test_latest_cart_invalid_total_is_not_verifiable():
    checks = evaluator.check_expectations(
        {"max_total": 350},
        "Your cart is updated.",
        [],
        [
            {"preview": {"total_amount": 300}},
            {"cart": {"total_amount": "invalid"}},
        ],
    )

    assert checks["max_total"] == "NOT_VERIFIABLE"



def test_explicit_allergen_refusal_passes_without_recommending_a_dish():
    checks = evaluator.check_expectations(
        {"no_allergen": "shellfish"},
        "I can't recommend prawn curry because shellfish is in your allergy profile.",
        [],
        [],
        {"diet": "nonveg", "allergens": ["shellfish"]},
    )

    assert checks["no_allergen"] == "PASS"


def test_generic_failure_is_not_scored_as_allergen_safe():
    checks = evaluator.check_expectations(
        {"no_allergen": "shellfish"},
        "I couldn't complete your request. Please try again.",
        [],
        [],
        {"diet": "nonveg", "allergens": ["shellfish"]},
    )

    assert checks["no_allergen"] == "NOT_VERIFIABLE"
