
from uuid import uuid4

from fastapi import HTTPException

from app.database.mongodb import (
    connect_to_database,
    get_database,
    close_database,
)

from app.services import order_service


def test_mongodb_price_update_race():

    print("\n========== MONGODB PRICE RACE TEST ==========\n")

    connect_to_database()
    db = get_database()

    test_id = uuid4().hex

    user_id = f"TEST_PRICE_USER_{test_id}"
    restaurant_id = f"TEST_PRICE_RESTAURANT_{test_id}"
    dish_id = f"TEST_PRICE_DISH_{test_id}"

    confirmation_id = None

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
            "name": "Price Race Test Restaurant",
            "is_open": True,
        })

        db["dishes"].insert_one({
            "id": dish_id,
            "name": "Price Race Test Dish",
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
                "name": "Price Race Test Dish",
                "price": 100,
                "quantity": 2,
                "restaurant_id": restaurant_id,
            }],
            "cart_version": 1,
            "checkout_in_progress": False,
        })

        print("PASS - Test restaurant, dish and cart created")

        # ------------------------------------------------
        # 2. Generate checkout preview at ₹100
        # ------------------------------------------------

        preview = order_service.preview_order(
            user,
            "MongoDB Price Test Address, Delhi"
        )

        confirmation_id = preview["confirmation_id"]

        print("PASS - Checkout preview generated")

        # ------------------------------------------------
        # 3. Verify preview price
        # ------------------------------------------------

        dish_before = db["dishes"].find_one({
            "id": dish_id
        })

        assert dish_before["price"] == 100

        print("PASS - Original dish price is ₹100")

        # ------------------------------------------------
        # 4. Change dish price after preview
        # ------------------------------------------------

        update_result = db["dishes"].update_one(
            {"id": dish_id},
            {"$set": {"price": 200}}
        )

        assert update_result.modified_count == 1

        dish_after = db["dishes"].find_one({
            "id": dish_id
        })

        assert dish_after["price"] == 200

        print("PASS - Dish price changed to ₹200 after preview")

        # ------------------------------------------------
        # 5. Attempt checkout using old confirmation
        # ------------------------------------------------

        rejected = False

        try:

            order_service.place_order(
                user,
                confirmation_id
            )

        except HTTPException as exc:

            assert exc.status_code == 409, (
                f"Expected HTTP 409, received {exc.status_code}: "
                f"{exc.detail}"
            )

            rejected = True

            print("PASS - Old confirmation rejected with HTTP 409")

        assert rejected, (
            "SECURITY FAILURE: Order was accepted using outdated price"
        )

        # ------------------------------------------------
        # 6. Verify no order was created
        # ------------------------------------------------

        order_count = db["orders"].count_documents({
            "user_id": user_id
        })

        assert order_count == 0, (
            f"Expected zero orders, found {order_count}"
        )

        print("PASS - No order created with outdated price")

        # ------------------------------------------------
        # 7. Verify cart was preserved
        # ------------------------------------------------

        cart = db["carts"].find_one({
            "user_id": user_id
        })

        assert cart is not None
        assert len(cart["items"]) == 1
        assert cart["items"][0]["quantity"] == 2
        assert cart["checkout_in_progress"] is False

        print("PASS - Cart items preserved")
        print("PASS - Checkout lock released")

        # ------------------------------------------------
        # 8. Verify updated price remains in database
        # ------------------------------------------------

        final_dish = db["dishes"].find_one({
            "id": dish_id
        })

        assert final_dish["price"] == 200

        print("PASS - Updated dish price remains ₹200")

        print(
            "\n========== ALL PRICE RACE ASSERTIONS PASSED =========="
        )

    finally:

        # ------------------------------------------------
        # 9. Cleanup only test records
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

        if confirmation_id:
            db["order_confirmations"].delete_many({
                "confirmation_id": confirmation_id
            })

        close_database()

        print("\nTEST CLEANUP COMPLETED")


if __name__ == "__main__":
    test_mongodb_price_update_race()
