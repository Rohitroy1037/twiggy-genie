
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
        dish = db["dishes"].find_one(
            {"id": TEST_DISH_ID},
            {"_id": 0}
        )

        if not dish:
            raise RuntimeError("Test dish not found")

        expected_price = dish["price"]

        print("Test dish:", TEST_DISH_ID)
        print("Database price:", expected_price)

        # Verify initial cart is empty.
        initial = await call_mcp_tool(
            token,
            "view_cart",
            {}
        )

        if initial.get("error"):
            raise RuntimeError(initial["error"])

        if initial["cart"]["items"]:
            raise RuntimeError(
                "Test requires an empty cart. "
                "Clean the test user's cart first."
            )

        print("\nPASS: Initial cart is empty")

        try:
            # Send two independent requests simultaneously.
            results = await asyncio.gather(
                call_mcp_tool(
                    token,
                    "add_to_cart",
                    {
                        "dish_id": TEST_DISH_ID,
                        "quantity": 1
                    }
                ),
                call_mcp_tool(
                    token,
                    "add_to_cart",
                    {
                        "dish_id": TEST_DISH_ID,
                        "quantity": 1
                    }
                )
            )

            print("\nCONCURRENT ADD RESULTS:")
            print(json.dumps(results, indent=2))

            successful_requests = [
                result for result in results
                if not result.get("error")
            ]

            assert len(successful_requests) == 2, (
                "FAIL: Both concurrent requests did not succeed."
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

            items = final_result["cart"]["items"]

            matching_items = [
                item for item in items
                if item["dish_id"] == TEST_DISH_ID
            ]

            assert len(matching_items) == 1, (
                "FAIL: Duplicate cart entries detected."
            )

            item = matching_items[0]

            assert item["quantity"] == 2, (
                f"FAIL: Expected quantity 2, got {item['quantity']}"
            )

            assert item["price"] == expected_price, (
                "FAIL: Cart price does not match database price."
            )

            assert item["subtotal"] == expected_price * 2, (
                "FAIL: Incorrect item subtotal."
            )

            assert final_result["cart"]["total_items"] == 2, (
                "FAIL: Incorrect total item count."
            )

            assert final_result["cart"]["total_amount"] == (
                expected_price * 2
            ), "FAIL: Incorrect cart total."

            print("\nPASS: No duplicate cart entries")
            print("PASS: Final quantity is exactly 2")
            print("PASS: Database price is correct")
            print("PASS: Item subtotal is correct")
            print("PASS: Cart total is correct")

        finally:
            # Cleanup even if an assertion fails.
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
