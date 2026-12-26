import asyncio
import os
import json
from pathlib import Path
from dotenv import load_dotenv

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

MCP_URL = "http://127.0.0.1:8001/mcp"
DISH_ID = "D0051"


def extract_response(result):
    if result.isError:
        raise RuntimeError(str(result.content))

    return json.loads(result.content[0].text)


async def main():

    token = os.getenv("TEST_USER_TOKEN")

    if not token:
        raise RuntimeError("TEST_USER_TOKEN missing")

    headers = {"Authorization": f"Bearer {token}"}

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read, write, _):

        async with ClientSession(read, write) as session:

            await session.initialize()

            # Verify initial cart is empty
            initial_result = await session.call_tool(
                "view_cart", {}
            )
            initial = extract_response(initial_result)

            assert len(initial["cart"]["items"]) == 0, (
                "Test requires an empty cart"
            )

            print("PASS: Initial cart is empty")

            # First addition: quantity 1
            first_result = await session.call_tool(
                "add_to_cart",
                {"dish_id": DISH_ID, "quantity": 1}
            )

            extract_response(first_result)
            print("PASS: First addition successful")

            # Second addition: quantity 2
            second_result = await session.call_tool(
                "add_to_cart",
                {"dish_id": DISH_ID, "quantity": 2}
            )

            extract_response(second_result)
            print("PASS: Second addition successful")

            # Verify cart
            final_result = await session.call_tool(
                "view_cart", {}
            )

            final_cart = extract_response(final_result)
            items = final_cart["cart"]["items"]

            print("\nFINAL CART:")
            print(json.dumps(final_cart, indent=2))

            # Exactly one entry for the dish
            matching_items = [
                item for item in items
                if item["dish_id"] == DISH_ID
            ]

            assert len(matching_items) == 1, (
                "Duplicate dish entries found"
            )

            item = matching_items[0]

            assert item["quantity"] == 3, (
                f"Expected quantity 3, got {item['quantity']}"
            )

            assert item["price"] == 231, (
                "Unexpected dish price"
            )

            assert item["subtotal"] == 693, (
                "Incorrect item subtotal"
            )

            assert final_cart["cart"]["total_items"] == 3
            assert final_cart["cart"]["total_amount"] == 693

            print("\nPASS: No duplicate dish entries")
            print("PASS: Quantity correctly merged to 3")
            print("PASS: Subtotal correctly calculated: Rs. 693")
            print("PASS: Cart total correctly calculated: Rs. 693")

            # Cleanup test cart
            cleanup = await session.call_tool(
                "add_to_cart",
                {"dish_id": DISH_ID, "quantity": 0}
            )

            extract_response(cleanup)

            print("PASS: Test cart cleaned up")


if __name__ == "__main__":
    asyncio.run(main())