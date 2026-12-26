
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


def get_safe_open_restaurant_and_dish():
    """Find an open Delhi restaurant and a safe vegetarian dish."""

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
                    "price": {"$lte": 500}
                },
                {"_id": 0},
                sort=[("price", 1)]
            )

            if dish:
                return restaurant, dish

        raise RuntimeError(
            "No suitable open Delhi restaurant and dish found."
        )

    finally:
        close_database()


def get_result_text(result):
    return "\n".join(
        item.text
        for item in getattr(result, "content", []) or []
        if hasattr(item, "text")
    )


def find_key(data, target):
    """Find a key recursively inside nested JSON."""

    if isinstance(data, dict):
        if target in data:
            return data[target]

        for value in data.values():
            found = find_key(value, target)
            if found is not None:
                return found

    elif isinstance(data, list):
        for value in data:
            found = find_key(value, target)
            if found is not None:
                return found

    return None


async def run_test():
    load_dotenv()

    token = os.getenv("TEST_CONCURRENT_TOKEN")

    if not token:
        raise RuntimeError(
            "TEST_CONCURRENT_TOKEN missing. Create the token first."
        )

    restaurant, dish = get_safe_open_restaurant_and_dish()

    print("\n========== CONCURRENT ORDER TEST ==========")
    print("Restaurant:", restaurant["name"])
    print("Restaurant ID:", restaurant["id"])
    print("Dish:", dish["name"])
    print("Dish ID:", dish["id"])
    print("Dish price:", dish["price"])

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read_stream, write_stream, _):

        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            # Step 1: Add one dish to cart.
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
                raise AssertionError("Could not add dish to cart.")

            print("PASS: Dish added to cart")

            # Step 2: Generate one confirmation ID.
            preview_result = await session.call_tool(
                "preview_order",
                {
                    "delivery_address": "Test Address, Delhi"
                }
            )

            preview_text = get_result_text(preview_result)
            print("\nORDER PREVIEW:")
            print(preview_text)

            if preview_result.isError:
                raise AssertionError("Order preview failed.")

            preview_data = json.loads(preview_text)
            confirmation_id = find_key(
                preview_data,
                "confirmation_id"
            )

            if not confirmation_id:
                raise AssertionError(
                    "Confirmation ID not found in preview response."
                )

            print("\nConfirmation ID:", confirmation_id)

            # Step 3: Send two requests simultaneously.
            async def place_order_request(request_number):
                try:
                    result = await session.call_tool(
                        "place_order",
                        {
                            "confirmation_id": confirmation_id,
                            "additional_confirmation": False
                        }
                    )

                    response_text = get_result_text(result)

                    print(
                        f"\nREQUEST {request_number} RESPONSE:"
                    )
                    print(response_text)

                    return {
                        "success": not result.isError,
                        "response": response_text
                    }

                except Exception as exc:
                    return {
                        "success": False,
                        "response": str(exc)
                    }

            results = await asyncio.gather(
                place_order_request(1),
                place_order_request(2)
            )

    successful = sum(1 for result in results if result["success"])
    rejected = len(results) - successful

    print("\n========== REQUEST SUMMARY ==========")
    print("Successful requests:", successful)
    print("Rejected requests:", rejected)

    if successful != 1 or rejected != 1:
        raise AssertionError(
            "Expected exactly one successful request "
            "and one rejected request."
        )

    print("PASS: Exactly one request succeeded")
    print("PASS: Duplicate request was rejected")

    # Step 4: Verify actual database records.
    try:
        connect_to_database()
        db = get_database()

        confirmation = db["order_confirmations"].find_one(
            {"confirmation_id": confirmation_id},
            {"_id": 0}
        )

        if not confirmation:
            raise AssertionError(
                "Confirmation record not found in MongoDB."
            )

        user_id = confirmation["user_id"]

        orders = list(
            db["orders"].find(
                {"user_id": user_id},
                {"_id": 0}
            )
        )

        if len(orders) != 1:
            raise AssertionError(
                f"Expected exactly one order, found {len(orders)}."
            )

        if confirmation["status"] != "used":
            raise AssertionError(
                "Confirmation status is not used."
            )

        print("\nPASS: Confirmation status = used")
        print("PASS: Exactly one order exists for test user")
        print("Order ID:", orders[0]["order_id"])
        print("Order amount:", orders[0]["total_amount"])
        print("Order status:", orders[0]["status"])

        print("\n========== ALL TESTS PASSED ==========")

    finally:
        close_database()


if __name__ == "__main__":
    asyncio.run(run_test())
