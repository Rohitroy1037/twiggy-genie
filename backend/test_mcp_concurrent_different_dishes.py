
import asyncio
import os
import json
from pathlib import Path
from dotenv import load_dotenv

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.database.mongodb import (
    connect_to_database,
    get_database,
    close_database
)

from app.services.guardrail_service import (
    filter_dishes_by_profile
)

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

MCP_URL = "http://127.0.0.1:8001/mcp"

FIRST_DISH_ID = "D0051"

TEST_USER_PROFILE = {
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Delhi",
    "budget": 5000
}


def parse_result(result):
    if result.isError:
        return {"error": str(result.content)}

    try:
        return json.loads(result.content[0].text)
    except (IndexError, json.JSONDecodeError):
        return {"error": str(result.content)}


async def call_mcp_tool(token, tool_name, arguments):

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read, write, _):

        async with ClientSession(read, write) as session:

            await session.initialize()

            result = await session.call_tool(
                tool_name,
                arguments
            )

            return parse_result(result)


async def main():

    token = os.getenv("TEST_USER_TOKEN")

    if not token:
        raise RuntimeError("TEST_USER_TOKEN missing")

    connect_to_database()
    db = get_database()

    try:
        first_dish = db["dishes"].find_one(
            {"id": FIRST_DISH_ID},
            {"_id": 0}
        )

        if not first_dish:
            raise RuntimeError("First test dish not found")

        restaurant_id = first_dish["restaurant_id"]

        # Find another dish from the same restaurant.
        candidates = list(
            db["dishes"].find(
                {
                    "restaurant_id": restaurant_id,
                    "id": {"$ne": FIRST_DISH_ID}
                },
                {"_id": 0}
            )
        )

        safe_candidates = filter_dishes_by_profile(
            candidates,
            TEST_USER_PROFILE
        )

        if not safe_candidates:
            raise RuntimeError(
                "No second safe dish found in the same restaurant."
            )

        second_dish = safe_candidates[0]

        second_dish_id = second_dish["id"]

        first_price = first_dish["price"]
        second_price = second_dish["price"]

        expected_total = first_price + second_price

        if expected_total > TEST_USER_PROFILE["budget"]:
            raise RuntimeError(
                "Combined dish price exceeds test user budget."
            )

        print("First dish:", FIRST_DISH_ID, restaurant_id)
        print("First price:", first_price)

        print("Second dish:", second_dish_id, restaurant_id)
        print("Second price:", second_price)

        print("Expected combined total:", expected_total)

        print("\nPASS: Both dishes belong to the same restaurant")
        print("PASS: Both dishes satisfy dietary/allergen rules")

        # Confirm initial cart is empty.
        initial = await call_mcp_tool(
            token,
            "view_cart",
            {}
        )

        if initial.get("error"):
            raise RuntimeError(initial["error"])

        if initial["cart"]["items"]:
            raise RuntimeError(
                "Test requires an empty cart. Clean the test user's cart."
            )

        print("\nPASS: Initial cart is empty")

        try:
            # Add two different dishes simultaneously.
            results = await asyncio.gather(
                call_mcp_tool(
                    token,
                    "add_to_cart",
                    {
                        "dish_id": FIRST_DISH_ID,
                        "quantity": 1
                    }
                ),
                call_mcp_tool(
                    token,
                    "add_to_cart",
                    {
                        "dish_id": second_dish_id,
                        "quantity": 1
                    }
                )
            )

            print("\nCONCURRENT ADD RESULTS:")
            print(json.dumps(results, indent=2))

            successful = [
                result for result in results
                if not result.get("error")
            ]

            assert len(successful) == 2, (
                "FAIL: Both concurrent requests were not successful."
            )

            print("\nPASS: Both concurrent requests succeeded")

            # Inspect final cart.
            final_result = await call_mcp_tool(
                token,
                "view_cart",
                {}
            )

            if final_result.get("error"):
                raise RuntimeError(final_result["error"])

            print("\nFINAL CART:")
            print(json.dumps(final_result, indent=2))

            cart = final_result["cart"]
            items = cart["items"]

            cart_dish_ids = [
                item["dish_id"] for item in items
            ]

            assert len(items) == 2, (
                "FAIL: Expected exactly two cart entries."
            )

            assert cart_dish_ids.count(FIRST_DISH_ID) == 1, (
                "FAIL: First dish missing or duplicated."
            )

            assert cart_dish_ids.count(second_dish_id) == 1, (
                "FAIL: Second dish missing or duplicated."
            )

            assert all(
                item["restaurant_id"] == restaurant_id
                for item in items
            ), "FAIL: Unexpected restaurant in cart."

            assert cart["total_items"] == 2, (
                "FAIL: Incorrect total item count."
            )

            assert cart["total_amount"] == expected_total, (
                "FAIL: Incorrect combined cart amount."
            )

            actual_prices = {
                item["dish_id"]: item["price"]
                for item in items
            }

            assert actual_prices[FIRST_DISH_ID] == first_price
            assert actual_prices[second_dish_id] == second_price

            print("\nPASS: Both different dishes exist in cart")
            print("PASS: No dish was lost during concurrent updates")
            print("PASS: No duplicate entries")
            print("PASS: Both dishes belong to the same restaurant")
            print("PASS: Individual prices are correct")
            print("PASS: Combined cart total is correct")

        finally:
            # Cleanup both test dishes.
            for dish_id in [FIRST_DISH_ID, second_dish_id]:

                cleanup = await call_mcp_tool(
                    token,
                    "add_to_cart",
                    {
                        "dish_id": dish_id,
                        "quantity": 0
                    }
                )

                print("\nCleanup:", dish_id)
                print(json.dumps(cleanup, indent=2))

            cleaned = await call_mcp_tool(
                token,
                "view_cart",
                {}
            )

            if cleaned.get("error"):
                raise RuntimeError(cleaned["error"])

            assert len(cleaned["cart"]["items"]) == 0, (
                "FAIL: Test cart cleanup failed."
            )

            print("\nPASS: Test cart cleaned up")

    finally:
        close_database()


if __name__ == "__main__":
    asyncio.run(main())
