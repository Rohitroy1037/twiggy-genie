from fastapi import HTTPException

from app.database.mongodb import (
    connect_to_database,
    get_database,
    close_database
)

from app.services.cart_service import (
    add_item_to_cart,
    get_user_cart,
    remove_cart_item
)


USER_A = {
    "user_id": "f28d21f3-2877-4441-852d-dc69d110a724",
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Delhi",
    "budget": 5000
}

USER_B = {
    "user_id": "cart-isolation-test-user-b-999",
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Delhi",
    "budget": 5000
}

DISH_A = "D0051"
DISH_B = "D0053"


def get_cart(db, user_id):
    return db["carts"].find_one(
        {"user_id": user_id},
        {"_id": 0}
    )


def get_item(cart, dish_id):
    if not cart:
        return None

    for item in cart.get("items", []):
        if item["dish_id"] == dish_id:
            return item

    return None


def main():

    connect_to_database()
    db = get_database()

    try:
        # ------------------------------------------
        # 1. ENSURE BOTH CARTS ARE EMPTY
        # ------------------------------------------

        for user in [USER_A, USER_B]:
            cart = get_cart(db, user["user_id"])

            if cart and cart.get("items"):
                raise RuntimeError(
                    f"Test requires empty cart for {user['user_id']}"
                )

        print("PASS: Both users have empty carts")

        # ------------------------------------------
        # 2. ADD DIFFERENT ITEMS
        # ------------------------------------------

        add_item_to_cart(
            user=USER_A,
            dish_id=DISH_A,
            quantity=1
        )

        add_item_to_cart(
            user=USER_B,
            dish_id=DISH_B,
            quantity=1
        )

        cart_a = get_cart(db, USER_A["user_id"])
        cart_b = get_cart(db, USER_B["user_id"])

        assert get_item(cart_a, DISH_A) is not None
        assert get_item(cart_b, DISH_B) is not None

        print("PASS: Both users added their own items")

        # ------------------------------------------
        # 3. USER B TRIES TO REMOVE USER A ITEM
        # ------------------------------------------

        try:
            remove_cart_item(
                user=USER_B,
                dish_id=DISH_A
            )

            raise AssertionError(
                "FAIL: User B removed User A's item"
            )

        except HTTPException as exc:
            assert exc.status_code == 404
            assert exc.detail == "Item not found in cart"

            print("\nPASS: User B cannot remove User A's item")
            print("Error:", exc.detail)

        # ------------------------------------------
        # 4. VERIFY USER A CART
        # ------------------------------------------

        cart_a = get_cart(db, USER_A["user_id"])

        item_a = get_item(cart_a, DISH_A)

        assert item_a is not None
        assert item_a["quantity"] == 1

        print("PASS: User A cart remains unchanged")

        # ------------------------------------------
        # 5. VERIFY USER B CART
        # ------------------------------------------

        cart_b = get_cart(db, USER_B["user_id"])

        item_b = get_item(cart_b, DISH_B)

        assert item_b is not None
        assert item_b["quantity"] == 1

        assert get_item(cart_b, DISH_A) is None

        print("PASS: User B cart remains unchanged")

        # ------------------------------------------
        # 6. USER B REMOVES OWN ITEM
        # ------------------------------------------

        remove_cart_item(
            user=USER_B,
            dish_id=DISH_B
        )

        cart_b = get_cart(db, USER_B["user_id"])

        assert cart_b is None or len(cart_b.get("items", [])) == 0

        print("PASS: User B can remove own item")

        # User A's cart must still be intact.
        cart_a = get_cart(db, USER_A["user_id"])

        assert get_item(cart_a, DISH_A) is not None

        print("PASS: User B removal does not affect User A")

        print("\n========== ALL CART ISOLATION TESTS PASSED ==========")

    finally:
        # Clean up only the test items.
        for user, dish_id in [
            (USER_A, DISH_A),
            (USER_B, DISH_B)
        ]:
            cart = get_cart(db, user["user_id"])

            if get_item(cart, dish_id):
                remove_cart_item(
                    user=user,
                    dish_id=dish_id
                )

        close_database()


if __name__ == "__main__":
    main()