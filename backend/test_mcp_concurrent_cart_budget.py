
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

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

MCP_URL = "http://127.0.0.1:8001/mcp"

TEST_DISH_ID = "D0051"
TEST_BUDGET = 500
REQUEST_QUANTITY = 2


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

    token = os.getenv("TEST_BUDGET_TOKEN")

    if not token:
        raise RuntimeError(
            "TEST_BUDGET_TOKEN missing. Generate the dedicated token first."
        )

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
        single_request_total = price * REQUEST_QUANTITY
        combined_total = single_request_total * 2

        print("Dish:", TEST_DISH_ID)
        print("Price:", price)
        print("Budget:", TEST_BUDGET)
        print("Each request total:", single_request_total)
        print("Combined request total:", combined_total)

        if single_request_total > TEST_BUDGET:
            raise RuntimeError(
                "Each individual request must be within the budget."
            )

        if combined_total <= TEST_BUDGET:
            raise RuntimeError(
                "Combined requests must exceed the budget."
            )

        # Confirm empty cart.
        initial = await call_mcp_tool(
            token,
            "view_cart",
            {}
        )

        if initial.get("error"):
            raise RuntimeError(initial["error"])

        if initial["cart"]["items"]:
            raise RuntimeError(
                "Test requires an empty cart. Clean this test user's cart."
            )

        print("\nPASS: Initial cart is empty")

        try:
            # Two simultaneous requests, each individually within budget.
            results = await asyncio.gather(
                call_mcp_tool(
                    token,
                    "add_to_cart",
                    {
                        "dish_id": TEST_DISH_ID,
                        "quantity": REQUEST_QUANTITY
                    }
                ),
                call_mcp_tool(
                    token,
                    "add_to_cart",
                    {
                        "dish_id": TEST_DISH_ID,
                        "quantity": REQUEST_QUANTITY
                    }
                )
            )

            print("\nCONCURRENT REQUEST RESULTS:")
            print(json.dumps(results, indent=2))

            successful = [
                result for result in results
                if not result.get("error")
            ]

            rejected = [
                result for result in results
                if result.get("error")
            ]

            print("\nSuccessful requests:", len(successful))
            print("Rejected requests:", len(rejected))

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

            actual_total = cart["total_amount"]
            actual_quantity = cart["total_items"]

            assert actual_total <= TEST_BUDGET, (
                f"FAIL: Budget exceeded. Total: {actual_total}"
            )

            print("\nPASS: Cart total does not exceed budget")

            # Both requests should not be accepted as separate additions.
            assert len(successful) == 1, (
                "FAIL: Expected exactly one successful request."
            )

            assert len(rejected) == 1, (
                "FAIL: Expected exactly one rejected request."
            )

            assert len(items) == 1, (
                "FAIL: Unexpected cart entries."
            )

            assert items[0]["dish_id"] == TEST_DISH_ID

            assert actual_quantity == REQUEST_QUANTITY, (
                f"FAIL: Expected quantity {REQUEST_QUANTITY}, "
                f"got {actual_quantity}"
            )

            assert actual_total == single_request_total, (
                "FAIL: Unexpected final cart amount."
            )

            print("PASS: Exactly one request was accepted")
            print("PASS: Second request was rejected")
            print("PASS: Final quantity is correct")
            print("PASS: Final amount is correct")

        finally:
            # Cleanup test cart.
            cleanup = await call_mcp_tool(
                token,
                "add_to_cart",
                {
                    "dish_id": TEST_DISH_ID,
                    "quantity": 0
                }
            )

            print("\nCLEANUP RESULT:")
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
