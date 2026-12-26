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

        # ------------------------------------------
        # 1. VERIFY EMPTY CART
        # ------------------------------------------

        initial = await call_mcp_tool(
            token,
            "view_cart",
            {}
        )

        if initial.get("error"):
            raise RuntimeError(initial["error"])

        if initial["cart"]["items"]:
            raise RuntimeError(
                "Test requires an empty cart."
            )

        print("\nPASS: Initial cart is empty")

        try:
            # ------------------------------------------
            # 2. ADD INITIAL ITEM
            # ------------------------------------------

            added = await call_mcp_tool(
                token,
                "add_to_cart",
                {
                    "dish_id": TEST_DISH_ID,
                    "quantity": 1
                }
            )

            if added.get("error"):
                raise RuntimeError(added["error"])

            print("PASS: Initial item added")

            # ------------------------------------------
            # 3. CONCURRENT ADD AND REMOVE
            # ------------------------------------------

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
                        "quantity": 0
                    }
                ),
                return_exceptions=True
            )

            print("\nCONCURRENT OPERATION RESULTS:")

            for index, result in enumerate(results, start=1):
                print(f"\nOperation {index}:")
                print(
                    result if isinstance(result, Exception)
                    else json.dumps(result, indent=2)
                )

            print("\nPASS: Both concurrent operations completed")

            # ------------------------------------------
            # 4. VERIFY FINAL CART CONSISTENCY
            # ------------------------------------------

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

            matching_items = [
                item for item in items
                if item["dish_id"] == TEST_DISH_ID
            ]

            assert len(matching_items) <= 1, (
                "FAIL: Duplicate cart entries detected."
            )

            if matching_items:
                item = matching_items[0]

                assert 1 <= item["quantity"] <= 20
                assert item["price"] == expected_price
                assert item["subtotal"] == (
                    item["quantity"] * expected_price
                )

                print("\nPASS: Item quantity is valid")
                print("PASS: Database price is correct")
                print("PASS: Item subtotal is correct")

            expected_total_items = sum(
                item["quantity"] for item in items
            )

            expected_total_amount = sum(
                item["quantity"] * item["price"]
                for item in items
            )

            assert cart["total_items"] == expected_total_items
            assert cart["total_amount"] == expected_total_amount

            print("PASS: Cart total items are consistent")
            print("PASS: Cart total amount is consistent")
            print("PASS: No duplicate entries detected")

        finally:
            # ------------------------------------------
            # 5. CLEANUP
            # ------------------------------------------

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