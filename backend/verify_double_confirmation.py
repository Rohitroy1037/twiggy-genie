
import json

from app.database.mongodb import (
    connect_to_database,
    get_database,
    close_database
)


ORDER_ID = "4cb9cf11-7150-4c83-a66b-c333dc3e6b9e"

CONFIRMATION_ID = "5f92a89c-c8bf-4bff-a3c2-a565326fe8b2"

EXPECTED_TOTAL = 2046


def main():

    print("\n========== MONGODB ORDER VERIFICATION ==========")

    try:
        # Step 1: Connect to MongoDB
        connect_to_database()

        db = get_database()

        print("\nPASS: MongoDB connected")

        # Step 2: Find placed order
        order = db["orders"].find_one(
            {"order_id": ORDER_ID},
            {"_id": 0}
        )

        if not order:
            raise AssertionError(
                "Order not found in MongoDB"
            )

        print("\nPASS: Order found")

        # Step 3: Verify order amount
        assert order["total_amount"] == EXPECTED_TOTAL

        print("PASS: Order total =", order["total_amount"])

        # Step 4: Verify order status
        assert order["status"] == "PLACED"

        print("PASS: Order status =", order["status"])

        # Step 5: Verify confirmation was consumed
        confirmation = db["order_confirmations"].find_one(
            {
                "confirmation_id": CONFIRMATION_ID,
                "status": "used"
            },
            {"_id": 0}
        )

        if not confirmation:
            raise AssertionError(
                "Confirmation ID was not marked as used"
            )

        print("PASS: Confirmation status = used")

        # Step 6: Verify confirmation belongs to same user
        assert (
            confirmation["user_id"] == order["user_id"]
        )

        print("PASS: Order and confirmation user IDs match")

        print("\n========== ALL VERIFICATIONS PASSED ==========")

        print("Order ID:", order["order_id"])
        print("Restaurant:", order["restaurant_name"])
        print("Amount: Rs.", order["total_amount"])
        print("Status:", order["status"])

    finally:
        close_database()


if __name__ == "__main__":
    main()
