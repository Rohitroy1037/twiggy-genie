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

    print("\n========== DIFFERENT CONFIRMATION CONCURRENCY TEST ==========\n")

    # 1. Verify cart is empty
    cart = await call_tool(TOKEN_A, "view_cart", {})
    cart_data = cart.get("cart", cart)

    if "error" in cart or cart_data.get("items"):
        print("STOP: User A cart is not empty.")
        print(cart)
        return

    print("PASS: User A cart is empty.")

    # 2. Add test dish
    added = await call_tool(
        TOKEN_A,
        "add_to_cart",
        {"dish_id": DISH_ID, "quantity": 1}
    )

    if "error" in added:
        print("FAIL: Could not add test dish:", added)
        return

    print("PASS: Test dish added.")

    # 3. Generate first confirmation
    preview_1 = await call_tool(
        TOKEN_A,
        "preview_order",
        {"delivery_address": "Test Address, Delhi"}
    )

    if "error" in preview_1:
        print("FAIL: First preview failed:", preview_1)
        return

    confirmation_1 = find_value(preview_1, "confirmation_id")

    # 4. Generate second confirmation
    preview_2 = await call_tool(
        TOKEN_A,
        "preview_order",
        {"delivery_address": "Test Address, Delhi"}
    )

    if "error" in preview_2:
        print("FAIL: Second preview failed:", preview_2)
        return

    confirmation_2 = find_value(preview_2, "confirmation_id")

    if not confirmation_1 or not confirmation_2:
        print("FAIL: Confirmation ID missing.")
        return

    if confirmation_1 == confirmation_2:
        print("FAIL: Both previews returned the same confirmation ID.")
        return

    print("PASS: Two different confirmation IDs generated.")

    # 5. Place orders simultaneously
    print("\nSending two simultaneous requests using different confirmations...\n")

    results = await asyncio.gather(
        call_tool(
            TOKEN_A,
            "place_order",
            {
                "confirmation_id": confirmation_1,
                "additional_confirmation": False
            }
        ),
        call_tool(
            TOKEN_A,
            "place_order",
            {
                "confirmation_id": confirmation_2,
                "additional_confirmation": False
            }
        ),
        return_exceptions=True
    )

    successful_orders = []

    for index, result in enumerate(results, start=1):
        print(f"Request {index} response:", result)

        if isinstance(result, Exception):
            print(f"Request {index} exception:", repr(result))
            continue

        order_id = find_value(result, "order_id")

        if order_id and "error" not in result:
            if order_id not in successful_orders:
                successful_orders.append(order_id)

    # 6. Evaluate
    print("\nUnique successful order count:", len(successful_orders))

    if len(successful_orders) == 1:
        print("PASS: Only one order was created for the cart.")
    elif len(successful_orders) == 0:
        print("FAIL: No order was created.")
    else:
        print("FAIL: Multiple orders were created from the same cart!")

    # 7. Cancel all successfully created test orders
    for order_id in successful_orders:
        cleanup = await call_tool(
            TOKEN_A,
            "cancel_order",
            {
                "order_id": order_id,
                "reason": "Different confirmation concurrency test cleanup"
            }
        )
        print("Order cleanup:", cleanup)

    # 8. Clean remaining test cart item if present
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
        print("\n========== DIFFERENT CONFIRMATION TEST PASSED ==========")
    else:
        print("\n========== DIFFERENT CONFIRMATION TEST NEEDS INVESTIGATION ==========")


if __name__ == "__main__":
    asyncio.run(main())
