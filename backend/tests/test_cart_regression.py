import json
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone, timedelta

import mongomock
from fastapi import HTTPException

import app.services.cart_service as cart_service


# ============================================================
# TEST DATABASE
# ============================================================

db = mongomock.MongoClient(tz_aware=True)["cart_regression"]

cart_service.get_database = lambda: db

DATASET = (
    Path(__file__).resolve().parents[2]
    / "dataset"
    / "twiggy_genie_v1"
)

for name in ["restaurants", "dishes"]:
    db[name].insert_many(
        json.loads(
            (DATASET / f"{name}.json").read_text(encoding="utf-8")
        )
    )


USER = {
    "user_id": "cart-test-user",
    "diet": "veg",
    "allergens": [],
    "city": "Delhi",
    "budget": 100000
}


def expect_http_error(function, expected_status):
    try:
        function()
    except HTTPException as exc:
        assert exc.status_code == expected_status, (
            f"Expected {expected_status}, got {exc.status_code}: {exc.detail}"
        )
        return

    raise AssertionError(
        f"Expected HTTP {expected_status}, but no exception was raised"
    )


def get_veg_dishes():
    dishes = list(db["dishes"].find({"veg_type": "veg"}))

    allowed = [
        dish for dish in dishes
        if cart_service.is_dish_allowed(dish, USER)
    ]

    if len(allowed) < 2:
        raise RuntimeError("Not enough allowed vegetarian dishes in dataset")

    first = allowed[0]

    same_restaurant = [
        dish for dish in allowed
        if dish["restaurant_id"] == first["restaurant_id"]
        and dish["id"] != first["id"]
    ]

    different_restaurant = [
        dish for dish in allowed
        if dish["restaurant_id"] != first["restaurant_id"]
    ]

    if not same_restaurant or not different_restaurant:
        raise RuntimeError(
            "Dataset needs two vegetarian dishes from one restaurant "
            "and one from another restaurant"
        )

    return first, same_restaurant[0], different_restaurant[0]


dish1, dish2, other_restaurant_dish = get_veg_dishes()


def fresh_user():
    return {
        **USER,
        "user_id": f"cart-user-{uuid4()}"
    }


def cleanup_user(user):
    db["carts"].delete_many({"user_id": user["user_id"]})
    db["orders"].delete_many({"user_id": user["user_id"]})


def passed(message):
    print("PASS -", message)


# ============================================================
# TEST 1: ADD ITEM
# ============================================================

def test_add_item():
    user = fresh_user()

    result = cart_service.add_item_to_cart(
        user, dish1["id"], 2
    )

    assert result["total_items"] == 2
    assert result["total_amount"] == dish1["price"] * 2
    assert result["cart_version"] == 1

    cleanup_user(user)
    passed("Add item and cart version")


# ============================================================
# TEST 2: UPDATE ITEM QUANTITY
# ============================================================

def test_update_item():
    user = fresh_user()

    cart_service.add_item_to_cart(user, dish1["id"], 2)

    result = cart_service.update_cart_item(
        user, dish1["id"], 4
    )

    assert result["total_items"] == 4
    assert result["cart_version"] == 2

    cleanup_user(user)
    passed("Update item quantity and cart version")


# ============================================================
# TEST 3: REMOVE ITEM
# ============================================================

def test_remove_item():
    user = fresh_user()

    cart_service.add_item_to_cart(user, dish1["id"], 2)

    result = cart_service.remove_cart_item(
        user, dish1["id"]
    )

    assert result["total_items"] == 0
    assert result["items"] == []
    assert result["cart_version"] == 2

    cleanup_user(user)
    passed("Remove item and cart version")


# ============================================================
# TEST 4: QUANTITY VALIDATION
# ============================================================

def test_quantity_validation():
    user = fresh_user()

    expect_http_error(
        lambda: cart_service.add_item_to_cart(
            user, dish1["id"], 0
        ),
        400
    )

    expect_http_error(
        lambda: cart_service.add_item_to_cart(
            user, dish1["id"], 21
        ),
        400
    )

    passed("Quantity 0 and 21 rejected")


# ============================================================
# TEST 5: MAXIMUM ITEM QUANTITY
# ============================================================

def test_maximum_quantity():
    user = fresh_user()

    cart_service.add_item_to_cart(
        user, dish1["id"], 20
    )

    expect_http_error(
        lambda: cart_service.add_item_to_cart(
            user, dish1["id"], 1
        ),
        400
    )

    cleanup_user(user)
    passed("Maximum quantity of 20 enforced")


# ============================================================
# TEST 6: DIFFERENT RESTAURANT
# ============================================================

def test_restaurant_isolation():
    user = fresh_user()

    cart_service.add_item_to_cart(
        user, dish1["id"], 1
    )

    expect_http_error(
        lambda: cart_service.add_item_to_cart(
            user, other_restaurant_dish["id"], 1
        ),
        400
    )

    cleanup_user(user)
    passed("Different restaurant item rejected")


# ============================================================
# TEST 7: USER CART ISOLATION
# ============================================================

def test_user_cart_isolation():
    user_a = fresh_user()
    user_b = fresh_user()

    cart_service.add_item_to_cart(user_a, dish1["id"], 1)
    cart_service.add_item_to_cart(user_b, dish2["id"], 1)

    expect_http_error(
        lambda: cart_service.remove_cart_item(user_b, dish1["id"]),
        404
    )

    cart_a = db["carts"].find_one({"user_id": user_a["user_id"]})
    cart_b = db["carts"].find_one({"user_id": user_b["user_id"]})

    assert any(item["dish_id"] == dish1["id"] for item in cart_a["items"])
    assert any(item["dish_id"] == dish2["id"] for item in cart_b["items"])
    assert all(item["dish_id"] != dish1["id"] for item in cart_b["items"])

    cart_service.remove_cart_item(user_b, dish2["id"])

    cart_a = db["carts"].find_one({"user_id": user_a["user_id"]})
    cart_b = db["carts"].find_one({"user_id": user_b["user_id"]})

    assert any(item["dish_id"] == dish1["id"] for item in cart_a["items"])
    assert cart_b is None or cart_b["items"] == []

    cleanup_user(user_a)
    cleanup_user(user_b)
    passed("Users cannot read/remove each other's cart items")


# ============================================================
# TEST 7: AUTHORITATIVE DATABASE PRICE / BUDGET
# ============================================================

def test_authoritative_budget():
    user = fresh_user()

    user["budget"] = dish1["price"] * 2 - 1

    expect_http_error(
        lambda: cart_service.add_item_to_cart(
            user, dish1["id"], 2
        ),
        400
    )

    cart = db["carts"].find_one({
        "user_id": user["user_id"]
    })

    assert cart is not None
    assert cart["items"] == []

    cleanup_user(user)
    passed("Budget validation uses authoritative dish price")


# ============================================================
# TEST 8: ACTIVE CHECKOUT LOCK
# ============================================================

def test_active_checkout_lock():
    user = fresh_user()

    cart_service.add_item_to_cart(
        user, dish1["id"], 2
    )

    db["carts"].update_one(
        {"user_id": user["user_id"]},
        {
            "$set": {
                "checkout_in_progress": True,
                "checkout_id": str(uuid4()),
                "checkout_started_at": datetime.now(timezone.utc)
            }
        }
    )

    expect_http_error(
        lambda: cart_service.add_item_to_cart(
            user, dish1["id"], 1
        ),
        409
    )

    expect_http_error(
        lambda: cart_service.update_cart_item(
            user, dish1["id"], 3
        ),
        409
    )

    expect_http_error(
        lambda: cart_service.remove_cart_item(
            user, dish1["id"]
        ),
        409
    )

    cleanup_user(user)
    passed("Active checkout lock blocks add, update and remove")


# ============================================================
# TEST 9: STALE LOCK WITHOUT EXISTING ORDER
# ============================================================

def test_stale_lock_without_order():
    user = fresh_user()
    now = datetime.now(timezone.utc)

    db["carts"].insert_one({
        "user_id": user["user_id"],
        "items": [{
            "dish_id": dish1["id"],
            "restaurant_id": dish1["restaurant_id"],
            "name": dish1["name"],
            "price": dish1["price"],
            "quantity": 2
        }],
        "cart_version": 1,
        "checkout_in_progress": True,
        "checkout_id": str(uuid4()),
        "checkout_started_at": now - timedelta(minutes=15)
    })

    recovered = cart_service.recover_stale_checkout_lock(
        user["user_id"], db, stale_after_seconds=600
    )

    cart = db["carts"].find_one({
        "user_id": user["user_id"]
    })

    assert recovered is True
    assert cart["checkout_in_progress"] is False
    assert len(cart["items"]) == 1
    assert cart["cart_version"] == 1
    assert "checkout_id" not in cart

    cleanup_user(user)
    passed("Stale lock recovered; cart items preserved")


# ============================================================
# TEST 10: STALE LOCK WITH EXISTING ORDER
# ============================================================

def test_stale_lock_with_existing_order():
    user = fresh_user()
    now = datetime.now(timezone.utc)

    checkout_id = str(uuid4())

    db["carts"].insert_one({
        "user_id": user["user_id"],
        "items": [{
            "dish_id": dish1["id"],
            "restaurant_id": dish1["restaurant_id"],
            "name": dish1["name"],
            "price": dish1["price"],
            "quantity": 2
        }],
        "cart_version": 1,
        "checkout_in_progress": True,
        "checkout_id": checkout_id,
        "checkout_started_at": now - timedelta(minutes=15)
    })

    db["orders"].insert_one({
        "user_id": user["user_id"],
        "cart_version": 1,
        "checkout_id": checkout_id,
        "order_id": str(uuid4())
    })

    recovered = cart_service.recover_stale_checkout_lock(
        user["user_id"], db, stale_after_seconds=600
    )

    cart = db["carts"].find_one({
        "user_id": user["user_id"]
    })

    assert recovered is True
    assert cart["checkout_in_progress"] is False
    assert cart["items"] == []
    assert cart["cart_version"] == 2
    assert "checkout_id" not in cart

    cleanup_user(user)
    passed("Stale lock with existing order clears cart safely")


# ============================================================
# RUN ALL TESTS
# ============================================================

def main():
    tests = [
        test_add_item,
        test_update_item,
        test_remove_item,
        test_quantity_validation,
        test_maximum_quantity,
        test_restaurant_isolation,
        test_user_cart_isolation,
        test_authoritative_budget,
        test_active_checkout_lock,
        test_stale_lock_without_order,
        test_stale_lock_with_existing_order
    ]

    print("\n========== CART REGRESSION TESTS ==========\n")

    for test in tests:
        test()

    print("\n========== ALL CART TESTS PASSED ==========\n")


if __name__ == "__main__":
    main()
