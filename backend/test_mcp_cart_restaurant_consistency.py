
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

# Must match the profile associated with TEST_USER_TOKEN.
TEST_USER_PROFILE = {
    "diet": "veg",
    "allergens": ["peanut"],
    "city": "Delhi",
    "budget": 5000
}


def parse_result(result):
    if result.isError:
        return {"error": str(result.content)}

    return json.loads(result.content[0].text)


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

        first_restaurant = first_dish["restaurant_id"]

        # Find dishes from other restaurants.
        candidates = list(
            db["dishes"].find(
                {
                    "restaurant_id": {"$ne": first_restaurant},
                    "veg_type": "veg"
                },
                {"_id": 0}
            )
        )

        # Apply the actual production dietary/allergen guardrail.
        safe_candidates = filter_dishes_by_profile(
            candidates,
            TEST_USER_PROFILE
        )

        if not safe_candidates:
            raise RuntimeError(
                "No safe second dish found for this test profile."
            )

        second_dish = safe_candidates[0]

        second_dish_id = second_dish["id"]
        second_restaurant = second_dish["restaurant_id"]

        if first_restaurant == second_restaurant:
            raise RuntimeError(
                "Test setup error: both dishes belong to same restaurant."
            )

        print("First dish:", FIRST_DISH_ID, first_restaurant)
        print("Second dish:", second_dish_id, second_restaurant)
        print("PASS: Both dishes satisfy the test user's profile")

        headers = {
            "Authorization": f"Bearer {token}"
        }

        async with streamablehttp_client(
            MCP_URL,
            headers=headers
        ) as (read, write, _):

            async with ClientSession(read, write) as session:

                await session.initialize()

                # Confirm empty cart.
                initial = parse_result(
                    await session.call_tool("view_cart", {})
                )

                if initial.get("error"):
                    raise RuntimeError(initial["error"])

                if initial["cart"]["items"]:
                    raise RuntimeError(
                        "Test requires an empty cart. "
                        "Please clean the test user's cart first."
                    )

                print("\nPASS: Initial cart is empty")

                # Add first restaurant dish.
                first_result = parse_result(
                    await session.call_tool(
                        "add_to_cart",
                        {
                            "dish_id": FIRST_DISH_ID,
                            "quantity": 1
                        }
                    )
                )

                if first_result.get("error"):
                    raise RuntimeError(first_result["error"])

                print("PASS: First restaurant dish added")

                # Attempt adding second restaurant dish.
                second_result = parse_result(
                    await session.call_tool(
                        "add_to_cart",
                        {
                            "dish_id": second_dish_id,
                            "quantity": 1
                        }
                    )
                )

                print("\nSECOND RESTAURANT ADD RESULT:")
                print(json.dumps(second_result, indent=2))

                # Inspect final cart.
                final_result = parse_result(
                    await session.call_tool("view_cart", {})
                )

                if final_result.get("error"):
                    raise RuntimeError(final_result["error"])

                print("\nFINAL CART:")
                print(json.dumps(final_result, indent=2))

                items = final_result["cart"]["items"]

                restaurant_ids = {
                    item["restaurant_id"] for item in items
                }

                dish_ids = {
                    item["dish_id"] for item in items
                }

                # Verify the second restaurant item was rejected.
                assert second_result.get("error"), (
                    "FAIL: System accepted a dish from another restaurant."
                )

                assert len(restaurant_ids) == 1, (
                    "FAIL: Mixed-restaurant cart detected."
                )

                assert first_dish["restaurant_id"] in restaurant_ids, (
                    "FAIL: Original restaurant is missing from cart."
                )

                assert FIRST_DISH_ID in dish_ids, (
                    "FAIL: Original cart item was unexpectedly removed."
                )

                assert second_dish_id not in dish_ids, (
                    "FAIL: Second restaurant dish exists in cart."
                )

                print(
                    "\nPASS: Second restaurant dish was rejected."
                )
                print(
                    "PASS: Original cart item remains unchanged."
                )
                print(
                    "PASS: Mixed-restaurant cart was prevented."
                )

                # Cleanup both test dishes.
                for dish_id in [FIRST_DISH_ID, second_dish_id]:
                    cleanup = await session.call_tool(
                        "add_to_cart",
                        {
                            "dish_id": dish_id,
                            "quantity": 0
                        }
                    )

                    print("Cleanup:", dish_id, cleanup.content)

                cleaned = parse_result(
                    await session.call_tool("view_cart", {})
                )

                assert len(cleaned["cart"]["items"]) == 0, (
                    "Test cleanup failed"
                )

                print("\nPASS: Test cart cleaned up")

    finally:
        close_database()


if __name__ == "__main__":
    asyncio.run(main())
