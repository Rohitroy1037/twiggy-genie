from datetime import datetime, timezone, timedelta
from uuid import uuid4

from app.database.mongodb import connect_to_database
from app.services.cart_service import recover_stale_checkout_lock

db = connect_to_database()

test_user_id = f"stale-order-test-{uuid4()}"
checkout_id = str(uuid4())
order_id = str(uuid4())
now = datetime.now(timezone.utc)

try:
    db["carts"].insert_one({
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
    })

    db["orders"].insert_one({
        "order_id": order_id,
        "user_id": test_user_id,
        "cart_version": 1,
        "checkout_id": checkout_id,
        "total_amount": 200,
        "status": "PLACED",
        "created_at": now
    })

    recovered = recover_stale_checkout_lock(
        user_id=test_user_id,
        db=db,
        stale_after_seconds=600
    )

    cart = db["carts"].find_one({"user_id": test_user_id})
    orders_count = db["orders"].count_documents({
        "user_id": test_user_id
    })

    assert recovered is True
    assert cart["checkout_in_progress"] is False
    assert cart["items"] == []
    assert cart["cart_version"] == 2
    assert orders_count == 1

    print("PASS: Existing order detected")
    print("PASS: Cart cleared")
    print("PASS: Checkout lock released")
    print("PASS: Cart version incremented")
    print("PASS: No duplicate order created")

finally:
    db["carts"].delete_one({"user_id": test_user_id})
    db["orders"].delete_many({"user_id": test_user_id})
    print("Test cleanup completed")
