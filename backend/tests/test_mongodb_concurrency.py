
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from app.database.mongodb import get_database
from app.services import order_service

from app.database.mongodb import connect_to_database, close_database


def test_real_mongodb_concurrency():

    print("\n========== REAL MONGODB CONCURRENCY TEST ==========\n")

    connect_to_database()
    db = get_database()

    test_id = uuid4().hex

    user_id = f"TEST_USER_{test_id}"
    restaurant_id = f"TEST_RESTAURANT_{test_id}"
    dish_id = f"TEST_DISH_{test_id}"

    confirmation_ids = []

    user = {
        "user_id": user_id,
        "diet": "veg",
        "allergens": [],
        "budget": 10000,
    }

    try:
        # ------------------------------------------------
        # 1. Create isolated test restaurant and dish
        # ------------------------------------------------

        db["restaurants"].insert_one({
            "id": restaurant_id,
            "name": "MongoDB Concurrency Test Restaurant",
            "is_open": True,
        })

        db["dishes"].insert_one({
            "id": dish_id,
            "name": "MongoDB Concurrency Test Dish",
            "restaurant_id": restaurant_id,
            "price": 100,
            "veg_type": "veg",
            "allergens": [],
            "prep_minutes": 10,
        })

        db["carts"].insert_one({
            "user_id": user_id,
            "items": [{
                "dish_id": dish_id,
                "name": "MongoDB Concurrency Test Dish",
                "price": 100,
                "quantity": 2,
                "restaurant_id": restaurant_id,
            }],
            "cart_version": 1,
            "checkout_in_progress": False,
        })

        print("PASS - Test records created in MongoDB")

        # ------------------------------------------------
        # 2. Generate two separate checkout confirmations
        # ------------------------------------------------

        preview_a = order_service.preview_order(
            user,
            "MongoDB Test Address, Delhi"
        )

        preview_b = order_service.preview_order(
            user,
            "MongoDB Test Address, Delhi"
        )

        confirmation_a = preview_a["confirmation_id"]
        confirmation_b = preview_b["confirmation_id"]

        confirmation_ids.extend([
            confirmation_a,
            confirmation_b,
        ])

        assert confirmation_a != confirmation_b

        print("PASS - Two separate confirmations generated")

        # ------------------------------------------------
        # 3. Execute both checkouts concurrently
        # ------------------------------------------------

        barrier = Barrier(2)

        def place_checkout(confirmation_id):

            barrier.wait(timeout=15)

            try:
                result = order_service.place_order(
                    user,
                    confirmation_id
                )

                return {
                    "success": True,
                    "order_id": result["order"]["order_id"],
                    "status": result["order"]["status"],
                }

            except Exception as exc:
                return {
                    "success": False,
                    "error": repr(exc),
                }

        with ThreadPoolExecutor(max_workers=2) as executor:

            future_a = executor.submit(
                place_checkout,
                confirmation_a
            )

            future_b = executor.submit(
                place_checkout,
                confirmation_b
            )

            result_a = future_a.result(timeout=60)
            result_b = future_b.result(timeout=60)

        print("\nCheckout A:", result_a)
        print("Checkout B:", result_b)

        # ------------------------------------------------
        # 4. Validate both responses
        # ------------------------------------------------

        assert result_a["success"], result_a
        assert result_b["success"], result_b

        assert result_a["order_id"] == result_b["order_id"], (
            "Different orders returned for the same cart"
        )

        print("\nPASS - Both requests returned the same order")

        # ------------------------------------------------
        # 5. Verify actual MongoDB order count
        # ------------------------------------------------

        orders = db["orders"].find({
            "user_id": user_id
        })

        order_list = list(orders)

        assert len(order_list) == 1, (
            f"Expected one order, found {len(order_list)}"
        )

        assert (
            order_list[0]["order_id"] == result_a["order_id"]
        )

        print("PASS - Exactly one order stored in MongoDB")

        # ------------------------------------------------
        # 6. Verify cart state
        # ------------------------------------------------

        cart = db["carts"].find_one({
            "user_id": user_id
        })

        assert cart is not None
        assert cart["items"] == []
        assert cart["checkout_in_progress"] is False
        assert cart["cart_version"] == 2

        print("PASS - MongoDB cart cleared exactly once")

        print(
            "\n========== REAL MONGODB CONCURRENCY PASSED =========="
        )

    finally:

        # ------------------------------------------------
        # 7. Cleanup only records belonging to this test
        # ------------------------------------------------

        db["orders"].delete_many({
            "user_id": user_id
        })

        db["carts"].delete_many({
            "user_id": user_id
        })

        db["restaurants"].delete_many({
            "id": restaurant_id
        })

        db["dishes"].delete_many({
            "id": dish_id
        })

        if confirmation_ids:
            db["order_confirmations"].delete_many({
                "confirmation_id": {
                    "$in": confirmation_ids
                }
            })

        print("\nTEST CLEANUP COMPLETED")
        close_database()



if __name__ == "__main__":
    test_real_mongodb_concurrency()
