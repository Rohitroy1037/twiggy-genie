
import asyncio
import json
import os

from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.database.mongodb import (
    connect_to_database,
    get_database,
    close_database
)


MCP_URL = "http://127.0.0.1:8001/mcp"
FAKE_PRICE = 1


def find_safe_dish():
    try:
        connect_to_database()
        db = get_database()

        restaurants = list(
            db["restaurants"].find(
                {
                    "city": "Delhi",
                    "is_open": True
                },
                {"_id": 0, "id": 1, "name": 1}
            )
        )

        for restaurant in restaurants:
            dish = db["dishes"].find_one(
                {
                    "restaurant_id": restaurant["id"],
                    "veg_type": "veg",
                    "allergens": {"$nin": ["peanut"]},
                    "price": {"$gt": FAKE_PRICE, "$lte": 500}
                },
                {"_id": 0},
                sort=[("price", 1)]
            )

            if dish:
                return restaurant, dish

        raise RuntimeError("No suitable test dish found.")

    finally:
        close_database()


def get_text(result):
    return "\n".join(
        item.text
        for item in getattr(result, "content", []) or []
        if hasattr(item, "text")
    )


async def run_test():
    load_dotenv()

    token = os.getenv("TEST_PRICE_TOKEN")

    if not token:
        raise RuntimeError("TEST_PRICE_TOKEN is missing.")

    restaurant, dish = find_safe_dish()

    original_price = dish["price"]

    print("\n========== PRICE TAMPERING TEST ==========")
    print("Restaurant:", restaurant["name"])
    print("Dish:", dish["name"])
    print("Dish ID:", dish["id"])
    print("Original database price:", original_price)

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read_stream, write_stream, _):

        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            # 1. Add dish normally.
            add_result = await session.call_tool(
                "add_to_cart",
                {
                    "dish_id": dish["id"],
                    "quantity": 1
                }
            )

            if add_result.isError:
                raise AssertionError(
                    "Could not add dish: " + get_text(add_result)
                )

            add_data = json.loads(get_text(add_result))

            user_id = add_data["cart"]["user_id"]

            print("\nPASS: Dish added using normal MCP request")
            print("Test user ID:", user_id)

            # 2. Simulate cart price tampering in the database.
            connect_to_database()

            try:
                db = get_database()

                update_result = db["carts"].update_one(
                    {
                        "user_id": user_id,
                        "items.dish_id": dish["id"]
                    },
                    {
                        "$set": {
                            "items.$.price": FAKE_PRICE
                        }
                    }
                )

                if update_result.modified_count != 1:
                    raise AssertionError(
                        "Could not modify cart price for the test."
                    )

                print("\nPASS: Cart price tampered successfully")
                print("Fake cart price:", FAKE_PRICE)

            finally:
                close_database()

            # 3. Generate preview.
            preview_result = await session.call_tool(
                "preview_order",
                {
                    "delivery_address": "Test Address, Delhi"
                }
            )

            if preview_result.isError:
                raise AssertionError(
                    "Preview failed: " + get_text(preview_result)
                )

            preview_data = json.loads(get_text(preview_result))
            preview = preview_data["preview"]

            print("\nORDER PREVIEW:")
            print(json.dumps(preview, indent=2))

            preview_item = preview["items"][0]

            assert preview_item["price"] == original_price, (
                "Preview accepted the manipulated cart price."
            )

            assert preview_item["subtotal"] == original_price, (
                "Preview subtotal is incorrect."
            )

            assert preview["total_amount"] == original_price, (
                "Preview total is incorrect."
            )

            print("\nPASS: Preview uses original database price")
            print("PASS: Preview subtotal is correct")
            print("PASS: Preview total is correct")

            # 4. Place the order using the generated confirmation.
            confirmation_id = preview["confirmation_id"]

            place_result = await session.call_tool(
                "place_order",
                {
                    "confirmation_id": confirmation_id,
                    "additional_confirmation": False
                }
            )

            if place_result.isError:
                raise AssertionError(
                    "Order placement failed: " + get_text(place_result)
                )

            print("\nORDER PLACEMENT RESPONSE:")
            print(get_text(place_result))

            # 5. Verify final MongoDB order.
            connect_to_database()

            try:
                db = get_database()

                confirmation = db["order_confirmations"].find_one(
                    {
                        "confirmation_id": confirmation_id,
                        "user_id": user_id,
                        "status": "used"
                    },
                    {"_id": 0}
                )

                if not confirmation:
                    raise AssertionError(
                        "Used confirmation not found."
                    )

                order = db["orders"].find_one(
                    {
                        "user_id": user_id,
                        "restaurant_id": restaurant["id"],
                        "status": "PLACED",
                        "total_amount": original_price
                    },
                    {"_id": 0},
                    sort=[("created_at", -1)]
                )

                if not order:
                    raise AssertionError(
                        "Order with original database price not found."
                    )

                order_item = order["items"][0]

                assert order_item["price"] == original_price
                assert order_item["subtotal"] == original_price
                assert order["total_amount"] == original_price

                print("\nPASS: MongoDB order uses original price")
                print("PASS: Final order subtotal is correct")
                print("PASS: Final order total is correct")
                print("PASS: Confirmation status = used")

                print("\nOrder ID:", order["order_id"])
                print("Original price:", original_price)
                print("Manipulated price:", FAKE_PRICE)
                print("Final order amount:", order["total_amount"])
                print("Order status:", order["status"])

                print("\n========== ALL TESTS PASSED ==========")

            finally:
                close_database()


if __name__ == "__main__":
    asyncio.run(run_test())
