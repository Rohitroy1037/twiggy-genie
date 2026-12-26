from datetime import datetime, timezone, timedelta
from uuid import uuid4

from app.database.mongodb import connect_to_database
from app.services.cart_service import recover_stale_checkout_lock

db = connect_to_database()

test_user_id = f"stale-lock-test-{uuid4()}"
checkout_id = str(uuid4())
now = datetime.now(timezone.utc)

test_cart = {
    "user_id": test_user_id,
    "items": [
        {
            "dish_id": "TEST_DISH",
            "restaurant_id": "TEST_RESTAURANT",
            "name": "Test Dish",
            "quantity": 2,
            "price": 100
        }
    ],
    "cart_version": 1,
    "checkout_in_progress": True,
    "checkout_id": checkout_id,
    "checkout_started_at": now - timedelta(minutes=15),
    "created_at": now,
    "updated_at": now
}

try:
    db["carts"].insert_one(test_cart)

    recovered = recover_stale_checkout_lock(
        user_id=test_user_id,
        db=db,
        stale_after_seconds=600
    )

    cart = db["carts"].find_one({"user_id": test_user_id})

    assert recovered is True, "Recovery did not happen"
    assert cart["checkout_in_progress"] is False, "Lock was not released"
    assert len(cart["items"]) == 1, "Cart items were not preserved"
    assert cart["cart_version"] == 1, "Cart version unexpectedly changed"

    print("PASS: Stale lock recovered")
    print("PASS: Checkout lock released")
    print("PASS: Cart items preserved")
    print("PASS: Cart version preserved")

finally:
    db["carts"].delete_one({"user_id": test_user_id})
    db["orders"].delete_many({"user_id": test_user_id})
    print("Test cleanup completed")
