
from fastapi import HTTPException

from app.database.mongodb import (
    connect_to_database,
    get_database,
    close_database
)

from app.services.cart_service import (
    add_item_to_cart,
    update_cart_item,
    remove_cart_item
)


TEST_USER = {
    "user_id": "f28d21f3-2877-4441-852d-dc69d110a724",
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Delhi",
    "budget": 500
}

TEST_DISH_ID = "D0051"


def get_test_cart(db):
    return db["carts"].find_one(
        {"user_id": TEST_USER["user_id"]},
        {"_id": 0}
    )


def get_test_item(db):
    cart = get_test_cart(db)

    if not cart:
        return None

    for item in cart.get("items", []):
        if item["dish_id"] == TEST_DISH_ID:
            return item

    return None


def main():

    connect_to_database()
    db = get_database()

    try:
        dish = db["dishes"].find_one(
            {"id": TEST_DISH_ID},
            {"_id": 0}
        )

        if not dish:
            raise RuntimeError("Test dish not found")

        price = dish["price"]

        print("Test dish:", TEST_DISH_ID)
        print("Database price:", price)
        print("Test budget:", TEST_USER["budget"])

        # Ensure test cart is empty.
        existing_cart = get_test_cart(db)

        if existing_cart and existing_cart.get("items"):
            raise RuntimeError(
                "Test requires an empty cart. "
                "Clean the test user's cart first."
            )

        print("\nPASS: Initial cart is empty")

        try:
            # ------------------------------------------
            # 1. ADD INITIAL ITEM
            # ------------------------------------------

            add_item_to_cart(
                user=TEST_USER,
                dish_id=TEST_DISH_ID,
                quantity=1
            )

            item = get_test_item(db)

            assert item is not None
            assert item["quantity"] == 1

            print("PASS: Initial quantity 1 added")

            # ------------------------------------------
            # 2. VALID QUANTITY UPDATE
            # ------------------------------------------

            updated_cart = update_cart_item(
                user=TEST_USER,
                dish_id=TEST_DISH_ID,
                quantity=2
            )

            item = get_test_item(db)

            assert item["quantity"] == 2
            assert item["price"] == price

            assert item["quantity"] * price == price * 2

            print("\nPASS: Quantity updated from 1 to 2")
            print("PASS: Updated subtotal:", price * 2)

            # ------------------------------------------
            # 3. BUDGET EXCEED UPDATE
            # ------------------------------------------

            try:
                update_cart_item(
                    user=TEST_USER,
                    dish_id=TEST_DISH_ID,
                    quantity=3
                )

                raise AssertionError(
                    "FAIL: Budget-exceeding update was accepted."
                )

            except HTTPException as exc:

                assert exc.status_code == 400

                print("\nPASS: Budget-exceeding update rejected")
                print("Error:", exc.detail)

            # Verify rejected update did not change cart.
            item = get_test_item(db)

            assert item["quantity"] == 2
            assert item["quantity"] * price == 462

            print("PASS: Cart unchanged after budget rejection")

            # ------------------------------------------
            # 4. INVALID QUANTITY VALIDATION
            # ------------------------------------------

            invalid_quantities = [0, -1, 21]

            for quantity in invalid_quantities:

                try:
                    update_cart_item(
                        user=TEST_USER,
                        dish_id=TEST_DISH_ID,
                        quantity=quantity
                    )

                    raise AssertionError(
                        f"FAIL: Invalid quantity {quantity} accepted."
                    )

                except HTTPException as exc:

                    assert exc.status_code == 400

                    print(
                        f"PASS: Invalid quantity {quantity} rejected"
                    )

                # Cart must remain unchanged.
                item = get_test_item(db)

                assert item["quantity"] == 2

            print(
                "PASS: Cart unchanged after invalid quantity attempts"
            )

            # ------------------------------------------
            # 5. MAXIMUM VALID QUANTITY BOUNDARY
            # ------------------------------------------

            update_cart_item(
                user=TEST_USER,
                dish_id=TEST_DISH_ID,
                quantity=20
            )

            item = get_test_item(db)

            # Quantity 20 is within range, but exceeds
            # the configured test budget of Rs. 500.
            raise AssertionError(
                "Unexpectedly reached maximum quantity update."
            )

        except HTTPException as exc:
            # The quantity 20 update should be rejected
            # by budget validation, not quantity validation.
            assert exc.status_code == 400

            item = get_test_item(db)

            assert item["quantity"] == 2

            print(
                "\nPASS: Quantity 20 rejected by budget validation"
            )
            print("Error:", exc.detail)

        finally:
            # ------------------------------------------
            # 6. CLEANUP
            # ------------------------------------------

            item = get_test_item(db)

            if item:
                remove_cart_item(
                    user=TEST_USER,
                    dish_id=TEST_DISH_ID
                )

            cleaned_cart = get_test_cart(db)

            assert (
                not cleaned_cart
                or len(cleaned_cart.get("items", [])) == 0
            ), "FAIL: Test cart cleanup failed."

            print("\nPASS: Test cart cleaned up")

    finally:
        close_database()


if __name__ == "__main__":
    main()
