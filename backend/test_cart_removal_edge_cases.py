from fastapi import HTTPException

from app.database.mongodb import (
    connect_to_database,
    get_database,
    close_database
)

from app.services.cart_service import (
    add_item_to_cart,
    remove_cart_item
)


TEST_USER = {
    "user_id": "f28d21f3-2877-4441-852d-dc69d110a724",
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Delhi",
    "budget": 5000
}

TEST_DISH_ID = "D0051"
NONEXISTENT_DISH_ID = "INVALID_DISH_999"


def get_cart(db):
    return db["carts"].find_one(
        {"user_id": TEST_USER["user_id"]},
        {"_id": 0}
    )


def main():

    connect_to_database()
    db = get_database()

    try:
        # Ensure test cart is empty.
        existing_cart = get_cart(db)

        if existing_cart and existing_cart.get("items"):
            raise RuntimeError(
                "Test requires an empty cart. "
                "Clean the test user's cart first."
            )

        print("PASS: Initial cart is empty")

        # ------------------------------------------
        # 1. ADD TEST ITEM
        # ------------------------------------------

        add_item_to_cart(
            user=TEST_USER,
            dish_id=TEST_DISH_ID,
            quantity=1
        )

        cart = get_cart(db)

        assert cart is not None
        assert len(cart.get("items", [])) == 1

        print("PASS: Test item added")

        # ------------------------------------------
        # 2. REMOVE EXISTING ITEM
        # ------------------------------------------

        result = remove_cart_item(
            user=TEST_USER,
            dish_id=TEST_DISH_ID
        )

        cart = get_cart(db)

        assert cart is None or len(cart.get("items", [])) == 0

        print("\nPASS: Existing item removed successfully")

        # ------------------------------------------
        # 3. REMOVE NONEXISTENT ITEM
        # ------------------------------------------

        try:
            remove_cart_item(
                user=TEST_USER,
                dish_id=NONEXISTENT_DISH_ID
            )

            raise AssertionError(
                "Nonexistent dish removal was accepted"
            )

        except HTTPException as exc:
            assert exc.status_code == 404
            assert exc.detail == "Item not found in cart"

            print("\nPASS: Nonexistent dish rejected")
            print("Error:", exc.detail)

        # ------------------------------------------
        # 4. REPEATED REMOVAL
        # ------------------------------------------

        try:
            remove_cart_item(
                user=TEST_USER,
                dish_id=TEST_DISH_ID
            )

            raise AssertionError(
                "Repeated removal was accepted"
            )

        except HTTPException as exc:
            assert exc.status_code == 404
            assert exc.detail == "Item not found in cart"

            print("\nPASS: Repeated removal rejected")
            print("Error:", exc.detail)

        # ------------------------------------------
        # 5. NONEXISTENT CART
        # ------------------------------------------

        nonexistent_user = {
            **TEST_USER,
            "user_id": "nonexistent-cart-test-user-999"
        }

        try:
            remove_cart_item(
                user=nonexistent_user,
                dish_id=TEST_DISH_ID
            )

            raise AssertionError(
                "Nonexistent cart removal was accepted"
            )

        except HTTPException as exc:
            assert exc.status_code == 404
            assert exc.detail == "Cart not found"

            print("\nPASS: Nonexistent cart rejected")
            print("Error:", exc.detail)

        # ------------------------------------------
        # 6. VERIFY ORIGINAL CART UNCHANGED
        # ------------------------------------------

        cart = get_cart(db)

        assert cart is None or len(cart.get("items", [])) == 0

        print("\nPASS: Original cart remains empty")

        print("\n========== ALL REMOVAL TESTS PASSED ==========")

    finally:
        # Safety cleanup if any test item remains.
        cart = get_cart(db)

        if cart:
            for item in cart.get("items", []):
                remove_cart_item(
                    user=TEST_USER,
                    dish_id=item["dish_id"]
                )

        close_database()


if __name__ == "__main__":
    main()