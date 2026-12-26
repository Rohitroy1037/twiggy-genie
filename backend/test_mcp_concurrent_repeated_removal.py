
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
TEST_DISH_ID = "D0051"
TOKEN = os.getenv("TEST_USER_TOKEN")


def parse_result(result):
    if result.isError:
        return {"error": str(result.content)}

    try:
        return json.loads(result.content[0].text)
    except (IndexError, json.JSONDecodeError):
        return {"error": str(result.content)}


async def call_mcp_tool(tool_name, arguments):
    headers = {"Authorization": f"Bearer {TOKEN}"}

    async with streamablehttp_client(
        MCP_URL, headers=headers
    ) as (read, write, _):

        async with ClientSession(read, write) as session:
            await session.initialize()

            result = await session.call_tool(
                tool_name, arguments
            )

            return parse_result(result)


def get_cart(data):
    if not isinstance(data, dict):
        return {}

    cart = data.get("cart", data)

    if not isinstance(cart, dict):
        return {}

    return cart


def has_test_dish(data):
    cart = get_cart(data)
    items = cart.get("items", [])

    return any(
        item.get("dish_id") == TEST_DISH_ID
        for item in items
    )


async def main():

    if not TOKEN:
        print("FAIL: TEST_USER_TOKEN environment variable missing.")
        return

    print("\n========== CONCURRENT REPEATED REMOVAL TEST ==========\n")

    # 1. Check initial cart
    initial = await call_mcp_tool("view_cart", {})

    if "error" in initial:
        print("FAIL: Could not read initial cart:", initial)
        return

    initial_cart = get_cart(initial)
    initial_items = initial_cart.get("items", [])

    if initial_items:
        print("STOP: Test cart is not empty.")
        print("Please use a dedicated empty test-user cart.")
        print("Existing items:", initial_items)
        return

    print("PASS: Initial cart is empty.")

    # 2. Add one test item
    added = await call_mcp_tool(
        "add_to_cart",
        {
            "dish_id": TEST_DISH_ID,
            "quantity": 1
        }
    )

    if "error" in added:
        print("FAIL: Could not add test item:", added)
        return

    print("PASS: Test item added.")

    # 3. Verify item exists
    before = await call_mcp_tool("view_cart", {})

    if "error" in before or not has_test_dish(before):
        print("FAIL: Test item not found before removal.")
        return

    print("PASS: Test item verified in cart.")

    # 4. Send two simultaneous removal requests
    print("\nSending two simultaneous removal requests...\n")

    results = await asyncio.gather(
        call_mcp_tool(
            "add_to_cart",
            {"dish_id": TEST_DISH_ID, "quantity": 0}
        ),
        call_mcp_tool(
            "add_to_cart",
            {"dish_id": TEST_DISH_ID, "quantity": 0}
        ),
        return_exceptions=True
    )

    success_count = 0
    error_count = 0

    for index, result in enumerate(results, start=1):
        print(f"Request {index}:", result)

        if isinstance(result, Exception):
            error_count += 1
        elif "error" in result:
            error_count += 1
        else:
            success_count += 1

    print("\nSuccessful responses:", success_count)
    print("Error responses:", error_count)

    # 5. Verify final cart
    final_cart = await call_mcp_tool("view_cart", {})

    if "error" in final_cart:
        print("FAIL: Could not verify final cart:", final_cart)
        return

    if has_test_dish(final_cart):
        print("FAIL: Test dish still exists in cart.")

        # Cleanup only the test dish
        cleanup = await call_mcp_tool(
            "add_to_cart",
            {"dish_id": TEST_DISH_ID, "quantity": 0}
        )

        print("Cleanup response:", cleanup)
        return

    print("\nPASS: Test dish is absent from final cart.")

    cart = get_cart(final_cart)

    print("Final cart items:", cart.get("items", []))
    print("Final total items:", cart.get("total_items"))
    print("Final total amount:", cart.get("total_amount"))

    if success_count >= 1:
        print("\nPASS: Concurrent repeated removal test completed.")

        if success_count == 2:
            print(
                "OBSERVATION: Both requests reported success. "
                "Possible check-and-delete race condition."
            )
        else:
            print(
                "OBSERVATION: One request succeeded and another "
                "was rejected or failed."
            )
    else:
        print("\nFAIL: No removal request reported success.")


if __name__ == "__main__":
    asyncio.run(main())
