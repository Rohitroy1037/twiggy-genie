import asyncio
import os
import json
import uuid
from pathlib import Path

from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

MCP_URL = "http://127.0.0.1:8001/mcp"
TOKEN = os.getenv("TEST_USER_TOKEN")
DISH_ID = "D0051"


def parse_result(result):
    if result.isError:
        return {"error": str(result.content)}

    try:
        return json.loads(result.content[0].text)
    except (IndexError, json.JSONDecodeError):
        return {"error": str(result.content)}


async def call_tool(name, arguments):
    headers = {"Authorization": f"Bearer {TOKEN}"}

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
    if not TOKEN:
        print("FAIL: TEST_USER_TOKEN is missing.")
        return

    print("\n========== ORDER CANCELLATION EDGE CASES ==========\n")

    # 1. Ensure test cart is empty
    cart = await call_tool("view_cart", {})

    if "error" in cart:
        print("FAIL: Could not read cart:", cart)
        return

    cart_data = cart.get("cart", cart)
    if cart_data.get("items"):
        print("STOP: Test cart is not empty.")
        print("Please inspect the cart before continuing.")
        return

    print("PASS: Test cart is empty.")

    # 2. Add a low-value test dish
    added = await call_tool(
        "add_to_cart",
        {"dish_id": DISH_ID, "quantity": 1}
    )

    if "error" in added:
        print("FAIL: Could not add test dish:", added)
        return

    print("PASS: Test dish added.")

    # 3. Preview order
    preview = await call_tool("preview_order", {"delivery_address": "Test Address, Delhi"})

    print("\nPreview response:", preview)

    if "error" in preview:
        print("FAIL: Order preview failed.")
        return

    confirmation_id = find_value(preview, "confirmation_id")

    if not confirmation_id:
        print("STOP: confirmation_id not found in preview.")
        return

    # 4. Place test order
    placed = await call_tool(
        "place_order",
        {
            "confirmation_id": confirmation_id,
            "additional_confirmation": False
        }
    )

    print("\nPlace order response:", placed)

    if "error" in placed:
        print("FAIL: Test order placement failed.")
        return

    order_id = find_value(placed, "order_id")

    if not order_id:
        print("STOP: Could not find order_id in placement response.")
        print("Please share the response for inspection.")
        return

    print("\nPASS: Test order placed.")
    print("Test Order ID:", order_id)

    # 5. Valid cancellation
    cancelled = await call_tool(
        "cancel_order",
        {
            "order_id": order_id,
            "reason": "Automated cancellation edge case test"
        }
    )

    print("\nValid cancellation response:", cancelled)

    if "error" in cancelled:
        print("FAIL: Valid order cancellation failed.")
        return

    status = find_value(cancelled, "status")

    if status and str(status).upper() == "CANCELLED":
        print("PASS: Valid order cancelled.")
    else:
        print("INFO: Cancellation response returned; status:", status)

    # 6. Verify order status through tracking
    tracked = await call_tool(
        "track_order",
        {"order_id": order_id}
    )

    print("\nTracking response after cancellation:", tracked)

    tracked_status = find_value(tracked, "status")

    if tracked_status and str(tracked_status).upper() == "CANCELLED":
        print("PASS: Tracking confirms CANCELLED status.")
    else:
        print("CHECK: Tracking status:", tracked_status)

    # 7. Try cancelling the already-cancelled order
    repeated = await call_tool(
        "cancel_order",
        {
            "order_id": order_id,
            "reason": "Repeated cancellation test"
        }
    )

    print("\nRepeated cancellation response:", repeated)

    if "error" in repeated:
        print("PASS: Repeated cancellation rejected.")
    else:
        repeated_status = find_value(repeated, "status")
        if repeated_status and str(repeated_status).upper() == "CANCELLED":
            print("CHECK: API accepted repeated cancellation.")
        else:
            print("CHECK: Unexpected repeated cancellation response.")

    # 8. Try cancelling a non-existent order
    fake_order_id = str(uuid.uuid4())

    nonexistent = await call_tool(
        "cancel_order",
        {
            "order_id": fake_order_id,
            "reason": "Non-existent order test"
        }
    )

    print("\nNon-existent order response:", nonexistent)

    if "error" in nonexistent:
        print("PASS: Non-existent order cancellation rejected.")
    else:
        print("FAIL: Non-existent order was not rejected.")

    print("\n========== TEST SUMMARY ==========")
    print("Created test order:", order_id)
    print("Valid cancellation: checked")
    print("Post-cancellation tracking: checked")
    print("Repeated cancellation: checked")
    print("Non-existent order: checked")
    print("\nReview all CHECK messages before marking the test complete.")


if __name__ == "__main__":
    asyncio.run(main())
