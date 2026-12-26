
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import mongomock

from app.services import order_service


def make_case():
    db = mongomock.MongoClient(tz_aware=True).db

    user = {
        "user_id": str(uuid4()),
        "diet": "veg",
        "allergens": [],
        "budget": 10000,
    }

    db["restaurants"].insert_one({
        "id": "R_CONCURRENT",
        "name": "Concurrency Test Restaurant",
        "is_open": True,
    })

    db["dishes"].insert_one({
        "id": "D_CONCURRENT",
        "name": "Concurrency Test Dish",
        "restaurant_id": "R_CONCURRENT",
        "price": 100,
        "veg_type": "veg",
        "allergens": [],
        "prep_minutes": 10,
    })

    db["carts"].insert_one({
        "user_id": user["user_id"],
        "items": [{
            "dish_id": "D_CONCURRENT",
            "name": "Concurrency Test Dish",
            "price": 100,
            "quantity": 2,
            "restaurant_id": "R_CONCURRENT",
        }],
        "cart_version": 1,
        "checkout_in_progress": False,
    })

    order_service.get_database = lambda: db

    return db, user


def test_concurrent_different_confirmations():

    print("\n========== CONCURRENT CHECKOUT TEST ==========\n")

    db, user = make_case()

    # Generate two separate confirmations for the same cart.
    preview_a = order_service.preview_order(
        user,
        "Test Address, Delhi"
    )

    preview_b = order_service.preview_order(
        user,
        "Test Address, Delhi"
    )

    confirmation_a = preview_a["confirmation_id"]
    confirmation_b = preview_b["confirmation_id"]

    assert confirmation_a != confirmation_b

    print("PASS - Two separate checkout confirmations generated")

    # Both workers wait until they can start together.
    barrier = Barrier(2)

    def place_checkout(confirmation_id):

        barrier.wait(timeout=10)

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

    # Execute both checkout requests concurrently.
    with ThreadPoolExecutor(max_workers=2) as executor:

        future_a = executor.submit(
            place_checkout,
            confirmation_a
        )

        future_b = executor.submit(
            place_checkout,
            confirmation_b
        )

        result_a = future_a.result(timeout=30)
        result_b = future_b.result(timeout=30)

    print("\nCheckout A:", result_a)
    print("Checkout B:", result_b)

    # Both requests should resolve to the same order.
    assert result_a["success"], (
        f"Checkout A failed: {result_a}"
    )

    assert result_b["success"], (
        f"Checkout B failed: {result_b}"
    )

    assert result_a["order_id"] == result_b["order_id"], (
        "Two different orders were returned for the same cart!"
    )

    print(
        "\nPASS - Both checkout requests returned the same order"
    )

    # Verify only one order exists.
    order_count = db["orders"].count_documents({
        "user_id": user["user_id"]
    })

    assert order_count == 1, (
        f"Expected exactly one order, found {order_count}"
    )

    print("PASS - Exactly one order exists in database")

    # Verify cart cleanup happened only once.
    cart = db["carts"].find_one({
        "user_id": user["user_id"]
    })

    assert cart["items"] == []

    assert cart["checkout_in_progress"] is False

    assert cart["cart_version"] == 2, (
        f"Unexpected cart version: {cart['cart_version']}"
    )

    print("PASS - Cart cleared exactly once")

    print("\n========== ALL CONCURRENCY ASSERTIONS PASSED ==========")


if __name__ == "__main__":
    test_concurrent_different_confirmations()
