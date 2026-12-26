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

            # Initial cart
            before_result = await session.call_tool("view_cart", {})
            before = extract_response(before_result)

            print("INITIAL CART:", before)

            assert any(
                item["dish_id"] == DISH_ID
                for item in before["cart"]["items"]
            ), "Test dish not found in cart"

            # Remove item using quantity 0
            remove_result = await session.call_tool(
                "add_to_cart",
                {
                    "dish_id": DISH_ID,
                    "quantity": 0
                }
            )

            print("\nREMOVE RESULT:", remove_result.content)

            assert not remove_result.isError, (
                "Removal tool returned an execution error"
            )

            # Verify final cart
            after_result = await session.call_tool("view_cart", {})
            after = extract_response(after_result)

            print("\nFINAL CART:", after)

            assert not any(
                item["dish_id"] == DISH_ID
                for item in after["cart"]["items"]
            ), "FAIL: Dish still exists in cart"

            assert after["cart"]["total_items"] == 0, (
                "FAIL: Cart item count is not zero"
            )

            assert after["cart"]["total_amount"] == 0, (
                "FAIL: Cart total is not zero"
            )

            print("\nPASS: Quantity 0 removes the item")
            print("PASS: Cart totals correctly updated")


if __name__ == "__main__":
    asyncio.run(main())