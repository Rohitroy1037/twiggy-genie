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
TOKEN_A = os.getenv("TEST_USER_TOKEN")
DISH_ID = "D0051"

PREVIOUS_ORDER_ID = "40a6e73c-c94c-4188-bfcc-72515ead7346"


def parse_result(result):
    if result.isError:
        return {"error": str(result.content)}

    try:
        return json.loads(result.content[0].text)
    except (IndexError, json.JSONDecodeError):
        return {"error": str(result.content)}


async def call_tool(token, name, arguments):
    headers = {"Authorization": f"Bearer {token}"}

    async with streamablehttp_client(
        MCP_URL, headers=headers
    ) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(name, arguments)
            return parse_result(result)


def find_value(data, key):
    if isinstance(data, dict):
        if key in data:
            return data[key]

        for value in data.values():
            found = find_value(value, key)
            if found is not None:
                return found

    elif isinstance(data, list):
        for value in data:
            found = find_value(value, key)
            if found is not None:
                return found

    return None


async def main():

    if not TOKEN_A:
        print("FAIL: TEST_USER_TOKEN missing.")
        return

    print("\n========== CONCURRENT CONFIRMATION TEST ==========\n")

    # 1. Cleanup previous incomplete test order
    print("Checking previous leftover order...")

    previous = await call_tool(
        TOKEN_A,
        "cancel_order",
        {
            "order_id": PREVIOUS_ORDER_ID,
            "reason": "Previous confirmation test cleanup"
        }
    )

    print("Previous order cleanup:", previous)

    # 2. Verify cart is empty
    cart = await call_tool(TOKEN_A, "view_cart", {})
    cart_data = cart.get("cart", cart)

    if "error" in cart or cart_data.get("items"):
        print("STOP: User A cart is not empty.")
        print(cart)
        return

    print("PASS: User A cart is empty.")

    # 3. Add test dish
    added = await call_tool(
        TOKEN_A,
        "add_to_cart",
        {"dish_id": DISH_ID, "quantity": 1}
    )

    if "error" in added:
        print("FAIL: Could not add test dish:", added)
        return

    print("PASS: Test dish added.")

    # 4. Generate confirmation
    preview = await call_tool(
        TOKEN_A,
        "preview_order",
        {"delivery_address": "Test Address, Delhi"}
    )

    if "error" in preview:
        print("FAIL: Preview failed:", preview)
        await call_tool(
            TOKEN_A, "add_to_cart",
            {"dish_id": DISH_ID, "quantity": 0}
        )
        return

    confirmation_id = find_value(preview, "confirmation_id")

    if not confirmation_id:
        print("FAIL: Confirmation ID missing:", preview)
        return

    print("PASS: Confirmation generated.")

    # 5. Send two simultaneous requests with SAME confirmation
    print("\nSending two simultaneous place_order requests...\n")

    results = await asyncio.gather(
        call_tool(
            TOKEN_A,
            "place_order",
            {
                "confirmation_id": confirmation_id,
                "additional_confirmation": False
            }
        ),
        call_tool(
            TOKEN_A,
            "place_order",
            {
                "confirmation_id": confirmation_id,
                "additional_confirmation": False
            }
        ),
        return_exceptions=True
    )

    successful_orders = []

    for index, result in enumerate(results, start=1):
        print(f"Request {index} response:", result)

        if isinstance(result, Exception):
            print(f"Request {index} raised exception:", repr(result))
            continue

        order_id = find_value(result, "order_id")

        if order_id and "error" not in result:
            successful_orders.append(order_id)

    # 6. Verify exactly one successful order
    print("\nSuccessful order count:", len(successful_orders))

    if len(successful_orders) == 1:
        print("PASS: Exactly one order was placed.")
    elif len(successful_orders) == 0:
        print("FAIL: No order was placed.")
    else:
        print("FAIL: Duplicate orders were placed!")

    # 7. Cleanup every successful test order
    for order_id in successful_orders:
        cleanup = await call_tool(
            TOKEN_A,
            "cancel_order",
            {
                "order_id": order_id,
                "reason": "Concurrent confirmation test cleanup"
            }
        )

        print("Order cleanup:", cleanup)

    # 8. Clean any remaining test cart item
    final_cart = await call_tool(TOKEN_A, "view_cart", {})
    final_cart_data = final_cart.get("cart", final_cart)

    if final_cart_data.get("items"):
        cleanup_cart = await call_tool(
            TOKEN_A,
            "add_to_cart",
            {"dish_id": DISH_ID, "quantity": 0}
        )
        print("Remaining cart cleanup:", cleanup_cart)

    # 9. Final result
    if len(successful_orders) == 1:
        print("\n========== CONCURRENT CONFIRMATION TEST PASSED ==========")
    else:
        print("\n========== CONCURRENT CONFIRMATION TEST FAILED ==========")


if __name__ == "__main__":
    asyncio.run(main())
