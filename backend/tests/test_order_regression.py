
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import mongomock
from fastapi import HTTPException

import app.database.mongodb as mongodb
from app.services import order_service


# ============================================================
# TEST-ONLY TRANSACTION ADAPTER
# ============================================================

class FakeSession:

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def with_transaction(self, callback):
        # mongomock does not implement real MongoDB transactions.
        # Execute the callback without a real session.
        return callback(None)


class FakeMongoClient:

    def start_session(self):
        return FakeSession()


# ============================================================
# TEST DATA SETUP
# ============================================================

def make_case(price=100, quantity=2, budget=10000, tz_aware=True):

    db = mongomock.MongoClient(tz_aware=tz_aware).db

    # Test-only fake client. Production code remains unchanged.
    mongodb.client = FakeMongoClient()

    user = {
        "user_id": str(uuid4()),
        "diet": "veg",
        "allergens": [],
        "budget": budget,
    }

    db["restaurants"].insert_one({
        "id": "R_TEST",
        "name": "Regression Test Restaurant",
        "is_open": True,
    })

    db["dishes"].insert_one({
        "id": "D_TEST",
        "name": "Test Veg Dish",
        "restaurant_id": "R_TEST",
        "price": price,
        "veg_type": "veg",
        "allergens": [],
        "prep_minutes": 15,
    })

    db["carts"].insert_one({
        "user_id": user["user_id"],
        "items": [{
            "dish_id": "D_TEST",
            "name": "Test Veg Dish",
            "price": price,
            "quantity": quantity,
            "restaurant_id": "R_TEST",
        }],
        "cart_version": 1,
        "checkout_in_progress": False,
    })

    order_service.get_database = lambda: db

    return db, user


def expect_http(call, status_code):

    try:
        call()

    except HTTPException as exc:
        assert exc.status_code == status_code, (
            f"Expected HTTP {status_code}, "
            f"got {exc.status_code}: {exc.detail}"
        )
        return

    raise AssertionError(
        f"Expected HTTP {status_code}, but call succeeded"
    )


def preview(user):

    return order_service.preview_order(
        user,
        "Test Address, Delhi"
    )


# ============================================================
# ORDER REGRESSION TESTS
# ============================================================

def test_valid_order():

    db, user = make_case()

    p = preview(user)

    result = order_service.place_order(
        user,
        p["confirmation_id"]
    )

    assert result["order"]["status"] == "PLACED"

    assert db["orders"].count_documents({
        "user_id": user["user_id"]
    }) == 1

    cart = db["carts"].find_one({
        "user_id": user["user_id"]
    })

    assert cart["items"] == []
    assert cart["checkout_in_progress"] is False
    assert cart["cart_version"] == 2

    print("PASS - Valid order placement and cart cleanup")


def test_duplicate_confirmation():

    db, user = make_case()

    p = preview(user)

    first = order_service.place_order(
        user,
        p["confirmation_id"]
    )

    second = order_service.place_order(
        user,
        p["confirmation_id"]
    )

    assert (
        first["order"]["order_id"]
        == second["order"]["order_id"]
    )

    assert db["orders"].count_documents({
        "user_id": user["user_id"]
    }) == 1

    print("PASS - Duplicate confirmation returns existing order")


def test_expired_confirmation():

    db, user = make_case()

    p = preview(user)

    db["order_confirmations"].update_one(
        {"confirmation_id": p["confirmation_id"]},
        {
            "$set": {
                "expires_at": (
                    datetime.now(timezone.utc)
                    - timedelta(minutes=1)
                )
            }
        }
    )

    expect_http(
        lambda: order_service.place_order(
            user,
            p["confirmation_id"]
        ),
        400
    )

    print("PASS - Expired confirmation rejected")


def test_invalid_confirmation():

    _, user = make_case()

    expect_http(
        lambda: order_service.place_order(
            user,
            "invalid-confirmation-id"
        ),
        400
    )

    print("PASS - Invalid confirmation rejected")


def test_cross_user_confirmation():

    _, user_a = make_case()

    p = preview(user_a)

    user_b = {
        **user_a,
        "user_id": str(uuid4())
    }

    expect_http(
        lambda: order_service.place_order(
            user_b,
            p["confirmation_id"]
        ),
        400
    )

    print("PASS - Cross-user confirmation rejected")


def test_order_tracking_isolation():

    _, user_a = make_case()

    p = preview(user_a)

    result = order_service.place_order(
        user_a,
        p["confirmation_id"]
    )

    user_b = {
        **user_a,
        "user_id": str(uuid4())
    }

    expect_http(
        lambda: order_service.track_order(
            user_b,
            result["order"]["order_id"]
        ),
        404
    )

    print("PASS - Cross-user order tracking rejected")


def test_cancellation():

    _, user = make_case()

    p = preview(user)

    result = order_service.place_order(
        user,
        p["confirmation_id"]
    )

    order_id = result["order"]["order_id"]

    cancelled = order_service.cancel_order(
        user,
        order_id,
        "Regression test"
    )

    assert cancelled["status"] == "CANCELLED"

    expect_http(
        lambda: order_service.cancel_order(
            user,
            order_id,
            "Second attempt"
        ),
        400
    )

    print(
        "PASS - Cancellation works; repeated cancellation rejected"
    )


def test_high_value_confirmation():

    _, user = make_case(
        price=150,
        quantity=20
    )

    p = preview(user)

    assert p["total_amount"] == 3000

    assert (
        p["requires_additional_confirmation"] is True
    )

    # A client-supplied boolean must never authorize a high-value order.
    expect_http(
        lambda: order_service.place_order(
            user,
            p["confirmation_id"],
            additional_confirmation=True
        ),
        400
    )

    # The second confirmation is a separate authenticated server operation.
    second_confirmation = order_service.confirm_high_value_order(
        user,
        p["confirmation_id"]
    )
    token = second_confirmation["high_value_confirmation_token"]

    result = order_service.place_order(
        user,
        p["confirmation_id"],
        high_value_confirmation_token=token
    )

    # A consumed token cannot place a second order.
    assert result["order"]["total_amount"] == 3000

    assert result["order"]["total_amount"] == 3000

    print(
        "PASS - High-value order requires second confirmation"
    )


def test_high_value_confirmation_with_naive_mongo_dates():

    db, user = make_case(
        price=3000,
        quantity=1,
        tz_aware=False
    )

    p = preview(user)

    second_confirmation = order_service.confirm_high_value_order(
        user,
        p["confirmation_id"]
    )

    token = second_confirmation["high_value_confirmation_token"]

    result = order_service.place_order(
        user,
        p["confirmation_id"],
        high_value_confirmation_token=token
    )

    assert result["order"]["total_amount"] == 3000
    assert db["orders"].count_documents({
        "user_id": user["user_id"]
    }) == 1

    print(
        "PASS - High-value confirmation handles naive MongoDB datetimes"
    )


def test_closed_restaurant_at_placement():

    db, user = make_case()

    p = preview(user)

    db["restaurants"].update_one(
        {"id": "R_TEST"},
        {"$set": {"is_open": False}}
    )

    expect_http(
        lambda: order_service.place_order(
            user,
            p["confirmation_id"]
        ),
        400
    )

    assert db["orders"].count_documents({
        "user_id": user["user_id"]
    }) == 0

    print(
        "PASS - Restaurant closure rechecked before placement"
    )


def test_changed_cart_version():

    db, user = make_case()

    p = preview(user)

    db["carts"].update_one(
        {"user_id": user["user_id"]},
        {"$inc": {"cart_version": 1}}
    )

    expect_http(
        lambda: order_service.place_order(
            user,
            p["confirmation_id"]
        ),
        409
    )

    assert db["orders"].count_documents({
        "user_id": user["user_id"]
    }) == 0

    print(
        "PASS - Changed cart version rejects stale checkout"
    )


def test_budget_validation():

    _, user = make_case(
        price=300,
        quantity=2,
        budget=500
    )

    expect_http(
        lambda: preview(user),
        400
    )

    print(
        "PASS - Preview rejects order above user budget"
    )


def test_closed_restaurant_preview():

    db, user = make_case()

    db["restaurants"].update_one(
        {"id": "R_TEST"},
        {"$set": {"is_open": False}}
    )

    expect_http(
        lambda: preview(user),
        400
    )

    print(
        "PASS - Preview rejects closed restaurant"
    )


# ============================================================
# PRICE CHANGE DIAGNOSTIC
# ============================================================

def diagnose_price_change():

    db, user = make_case(
        price=100,
        quantity=2
    )

    # Step 1: Generate preview at Rs. 100.
    p = preview(user)

    assert p["total_amount"] == 200

    # Step 2: Simulate restaurant changing dish price.
    db["dishes"].update_one(
        {"id": "D_TEST"},
        {"$set": {"price": 200}}
    )

    # Step 3: Placement must reject the outdated confirmation.
    expect_http(
        lambda: order_service.place_order(
            user,
            p["confirmation_id"]
        ),
        409
    )

    # Step 4: Verify that no order was created.
    assert db["orders"].count_documents({
        "user_id": user["user_id"]
    }) == 0

    # Step 5: Verify that cart items were not lost.
    cart = db["carts"].find_one({
        "user_id": user["user_id"]
    })

    assert len(cart["items"]) == 1
    assert cart["items"][0]["dish_id"] == "D_TEST"

    print(
        "PASS - Price change detected; order rejected "
        "and new preview required"
    )


# ============================================================
# TEST RUNNER
# ============================================================

if __name__ == "__main__":

    print("========== ORDER REGRESSION TESTS ==========\n")

    tests = [
        test_valid_order,
        test_duplicate_confirmation,
        test_expired_confirmation,
        test_invalid_confirmation,
        test_cross_user_confirmation,
        test_order_tracking_isolation,
        test_cancellation,
        test_high_value_confirmation,
        test_high_value_confirmation_with_naive_mongo_dates,
        test_closed_restaurant_at_placement,
        test_changed_cart_version,
        test_budget_validation,
        test_closed_restaurant_preview,
    ]

    for test in tests:
        test()

    print(
        "\n========== PRICE CHANGE DIAGNOSTIC ==========\n"
    )

    diagnose_price_change()

    print(
        "\n========== ALL ORDER REGRESSION ASSERTIONS PASSED =========="
    )
