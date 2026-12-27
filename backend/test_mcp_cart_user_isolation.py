from uuid import uuid4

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
    # Always use fresh synthetic IDs. Never point this manual integration
    # test at a real customer account or assume an existing cart is empty.
    user_a = {
        "user_id": f"cart-isolation-smoke-a-{uuid4().hex}",
        "diet": "veg",
        "allergens": ["peanut"],
        "city": "Delhi",
        "budget": 5000
    }
    user_b = {
        "user_id": f"cart-isolation-smoke-b-{uuid4().hex}",
        "diet": "veg",
        "allergens": ["peanut"],
        "city": "Delhi",
        "budget": 5000
    }

    connect_to_database()
    db = get_database()
    test_user_ids = [user_a["user_id"], user_b["user_id"]]

    try:
        add_item_to_cart(user=user_a, dish_id=DISH_A, quantity=1)
        add_item_to_cart(user=user_b, dish_id=DISH_B, quantity=1)

        cart_a = get_cart(db, user_a["user_id"])
        cart_b = get_cart(db, user_b["user_id"])

        assert get_item(cart_a, DISH_A) is not None
        assert get_item(cart_b, DISH_B) is not None
        print("PASS: Both synthetic users added their own items")

        try:
            remove_cart_item(user=user_b, dish_id=DISH_A)
            raise AssertionError("User B removed User A's item")
        except HTTPException as exc:
            assert exc.status_code == 404
            assert exc.detail == "Item not found in cart"
            print("PASS: User B cannot remove User A's item")

        cart_a = get_cart(db, user_a["user_id"])
        cart_b = get_cart(db, user_b["user_id"])

        assert get_item(cart_a, DISH_A) is not None
        assert get_item(cart_b, DISH_B) is not None
        assert get_item(cart_b, DISH_A) is None
        print("PASS: Both carts remain isolated")

        remove_cart_item(user=user_b, dish_id=DISH_B)

        cart_a = get_cart(db, user_a["user_id"])
        cart_b = get_cart(db, user_b["user_id"])

        assert get_item(cart_a, DISH_A) is not None
        assert cart_b is None or cart_b.get("items", []) == []
        print("PASS: Removing User B's item leaves User A's cart unchanged")
        print("\n========== ALL CART ISOLATION TESTS PASSED ==========")

    finally:
        # Delete only documents belonging to the two freshly generated test IDs.
        db["carts"].delete_many({"user_id": {"$in": test_user_ids}})
        close_database()


if __name__ == "__main__":
    main()
