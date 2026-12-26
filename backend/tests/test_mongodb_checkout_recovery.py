
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException

from app.database.mongodb import (
    connect_to_database,
    get_database,
    close_database,
)

from app.services import order_service, cart_service


# ============================================================
# FAILURE INJECTION: Fail only the first order insertion
# ============================================================

class FailOnceCollection:

    def __init__(self, collection):
        self.collection = collection
        self.should_fail = True

    def insert_one(self, document, *args, **kwargs):

        if self.should_fail:
            self.should_fail = False
            raise RuntimeError("Simulated MongoDB order insertion failure")

        return self.collection.insert_one(
            document,
            *args,
            **kwargs
        )

    def __getattr__(self, name):
        return getattr(self.collection, name)


class DatabaseProxy:

    def __init__(self, database):
        self.database = database
        self.orders_proxy = FailOnceCollection(
            database["orders"]
        )

    def __getitem__(self, collection_name):

        if collection_name == "orders":
            return self.orders_proxy

        return self.database[collection_name]


# ============================================================
# MAIN TEST
# ============================================================

def test_mongodb_checkout_recovery():

    print("\n========== MONGODB CHECKOUT RECOVERY TEST ==========\n")

    connect_to_database()
    db = get_database()

    test_id = uuid4().hex

    user_id = f"TEST_RECOVERY_USER_{test_id}"
    restaurant_id = f"TEST_RECOVERY_RESTAURANT_{test_id}"
    dish_id = f"TEST_RECOVERY_DISH_{test_id}"

    user = {
        "user_id": user_id,
        "diet": "veg",
        "allergens": [],
        "budget": 10000,
    }

    original_order_get_database = order_service.get_database

    confirmation_id = None

    try:

        # ----------------------------------------------------
        # 1. Create test restaurant and dish
        # ----------------------------------------------------

        db["restaurants"].insert_one({
            "id": restaurant_id,
            "name": "Checkout Recovery Test Restaurant",
            "is_open": True,
        })

        db["dishes"].insert_one({
            "id": dish_id,
            "name": "Checkout Recovery Test Dish",
            "restaurant_id": restaurant_id,
            "price": 100,
            "veg_type": "veg",
            "allergens": [],
            "prep_minutes": 10,
        })

        print("PASS - Test restaurant and dish created")

        # ----------------------------------------------------
        # 2. Test active checkout lock
        # ----------------------------------------------------

        db["carts"].insert_one({
            "user_id": user_id,
            "items": [{
                "dish_id": dish_id,
                "name": "Checkout Recovery Test Dish",
                "restaurant_id": restaurant_id,
                "price": 100,
                "quantity": 2,
            }],
            "cart_version": 1,
            "checkout_in_progress": True,
            "checkout_id": f"LOCK_{test_id}",
            "checkout_started_at": datetime.now(timezone.utc),
        })

        def expect_locked(operation, description):

            try:
                operation()

            except HTTPException as exc:

                assert exc.status_code == 409, (
                    f"{description}: expected HTTP 409, "
                    f"received {exc.status_code}"
                )

                print(f"PASS - {description} rejected with HTTP 409")
                return

            raise AssertionError(
                f"FAIL - {description} was allowed during checkout"
            )

        expect_locked(
            lambda: cart_service.add_item_to_cart(
                user, dish_id, 1
            ),
            "Add item during active checkout"
        )

        expect_locked(
            lambda: cart_service.update_cart_item(
                user, dish_id, 3
            ),
            "Update item during active checkout"
        )

        expect_locked(
            lambda: cart_service.remove_cart_item(
                user, dish_id
            ),
            "Remove item during active checkout"
        )

        locked_cart = db["carts"].find_one({
            "user_id": user_id
        })

        assert locked_cart["cart_version"] == 1
        assert locked_cart["items"][0]["quantity"] == 2
        assert locked_cart["checkout_in_progress"] is True

        print("PASS - Locked cart remained unchanged")

        # ----------------------------------------------------
        # 3. Release manually created test lock
        # ----------------------------------------------------

        db["carts"].update_one(
            {"user_id": user_id},
            {
                "$set": {
                    "checkout_in_progress": False
                },
                "$unset": {
                    "checkout_id": "",
                    "checkout_started_at": "",
                }
            }
        )

        # ----------------------------------------------------
        # 4. Generate real checkout preview
        # ----------------------------------------------------

        preview = order_service.preview_order(
            user,
            "MongoDB Recovery Test Address, Delhi"
        )

        confirmation_id = preview["confirmation_id"]

        assert preview["total_amount"] == 200

        print("PASS - Checkout preview generated")

        # ----------------------------------------------------
        # 5. Inject one order insertion failure
        # ----------------------------------------------------

        proxy = DatabaseProxy(db)

        order_service.get_database = lambda: proxy

        failure_detected = False

        try:

            order_service.place_order(
                user,
                confirmation_id
            )

        except RuntimeError as exc:

            assert "Simulated MongoDB" in str(exc)

            failure_detected = True

            print("PASS - Simulated order insertion failure")

        assert failure_detected, (
            "Expected simulated insertion failure did not occur"
        )

        # ----------------------------------------------------
        # 6. Verify checkout lock released
        # ----------------------------------------------------

        cart = db["carts"].find_one({
            "user_id": user_id
        })

        assert cart["checkout_in_progress"] is False
        assert "checkout_id" not in cart
        assert "checkout_started_at" not in cart

        print("PASS - Checkout lock released after failure")

        # ----------------------------------------------------
        # 7. Verify cart preserved
        # ----------------------------------------------------

        assert len(cart["items"]) == 1
        assert cart["items"][0]["dish_id"] == dish_id
        assert cart["items"][0]["quantity"] == 2
        assert cart["cart_version"] == 1

        print("PASS - Cart items and version preserved")

        # ----------------------------------------------------
        # 8. Verify confirmation restored
        # ----------------------------------------------------

        confirmation = db["order_confirmations"].find_one({
            "confirmation_id": confirmation_id,
            "user_id": user_id,
        })

        assert confirmation is not None
        assert confirmation["status"] == "pending"
        assert "used_at" not in confirmation

        print("PASS - Confirmation restored to pending")

        # ----------------------------------------------------
        # 9. Restore real database access and retry
        # ----------------------------------------------------

        order_service.get_database = original_order_get_database

        retry_result = order_service.place_order(
            user,
            confirmation_id
        )

        order_id = retry_result["order"]["order_id"]

        print("PASS - Checkout retry succeeded")

        # ----------------------------------------------------
        # 10. Verify exactly one order
        # ----------------------------------------------------

        order_count = db["orders"].count_documents({
            "user_id": user_id
        })

        assert order_count == 1

        print("PASS - Exactly one order created")

        # ----------------------------------------------------
        # 11. Verify final cart state
        # ----------------------------------------------------

        final_cart = db["carts"].find_one({
            "user_id": user_id
        })

        assert final_cart["items"] == []
        assert final_cart["checkout_in_progress"] is False
        assert final_cart["cart_version"] == 2

        print("PASS - Cart cleared after successful retry")

        print(
            "\n========== ALL CHECKOUT RECOVERY ASSERTIONS PASSED =========="
        )

    finally:

        # Restore original function even if an assertion fails.
        order_service.get_database = original_order_get_database

        # ----------------------------------------------------
        # Cleanup only this test's records
        # ----------------------------------------------------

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

        if confirmation_id:
            db["order_confirmations"].delete_many({
                "confirmation_id": confirmation_id
            })

        close_database()

        print("\nTEST CLEANUP COMPLETED")


if __name__ == "__main__":
    test_mongodb_checkout_recovery()
