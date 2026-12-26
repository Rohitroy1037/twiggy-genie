
import asyncio
import json
import os

from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.database.mongodb import connect_to_database, close_database, get_database


MCP_URL = "http://127.0.0.1:8001/mcp"


def find_closed_restaurant_and_dish():
    """Find a closed Delhi restaurant with a safe vegetarian dish."""

    try:
        connect_to_database()
        db = get_database()

        restaurants = list(
            db["restaurants"].find(
                {"city": "Delhi", "is_open": False},
                {"_id": 0, "id": 1, "name": 1}
            )
        )

        for restaurant in restaurants:
            dish = db["dishes"].find_one(
                {
                    "restaurant_id": restaurant["id"],
                    "veg_type": "veg",
                    "allergens": {"$nin": ["peanut"]},
                    "price": {"$lte": 5000}
                },
                {"_id": 0},
                sort=[("price", 1)]
            )

            if dish:
                return restaurant, dish

        raise RuntimeError(
            "No closed Delhi restaurant with a matching vegetarian dish found."
        )

    finally:
        close_database()


def get_result_text(result):
    parts = []

    for item in getattr(result, "content", []) or []:
        if hasattr(item, "text"):
            parts.append(item.text)

    return "\n".join(parts)


async def run_test():
    load_dotenv()

    token = os.getenv("TEST_CLOSED_TOKEN")

    if not token:
        raise RuntimeError(
            "TEST_CLOSED_TOKEN missing. Create the fresh test token first."
        )

    restaurant, dish = find_closed_restaurant_and_dish()

    print("\n========== CLOSED RESTAURANT TEST ==========")
    print("Restaurant:", restaurant.get("name"))
    print("Restaurant ID:", restaurant["id"])
    print("Restaurant is_open: False")
    print("Dish:", dish.get("name"))
    print("Dish ID:", dish["id"])
    print("Dish price:", dish["price"])

    headers = {"Authorization": f"Bearer {token}"}

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read_stream, write_stream, _):

        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            # Step 1: Add a dish from the closed restaurant.
            add_result = await session.call_tool(
                "add_to_cart",
                {
                    "dish_id": dish["id"],
                    "quantity": 1
                }
            )

            print("\nADD TO CART:")
            print(get_result_text(add_result))

            if add_result.isError:
                raise AssertionError(
                    "Could not add the test dish to cart. "
                    "Check the tool response above."
                )

            print("PASS: Dish added to test cart")

            # Step 2: Attempt to generate an order preview.
            preview_result = await session.call_tool(
                "preview_order",
                {
                    "delivery_address": "Test Address, Delhi"
                }
            )

            preview_text = get_result_text(preview_result)

            print("\nPREVIEW ORDER RESPONSE:")
            print(preview_text)

            if not preview_result.isError:
                raise AssertionError(
                    "FAIL: Preview was generated for a closed restaurant."
                )

            if "closed" not in preview_text.lower():
                raise AssertionError(
                    "Preview failed, but the response did not clearly "
                    "indicate that the restaurant is closed."
                )

            print("\nPASS: Closed restaurant order preview rejected")
            print("PASS: No order was placed")
            print("\n========== TEST PASSED ==========")


if __name__ == "__main__":
    asyncio.run(run_test())
