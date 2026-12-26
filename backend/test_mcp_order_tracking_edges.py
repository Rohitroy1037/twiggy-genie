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

USER_A_TOKEN = os.getenv("TEST_USER_TOKEN")
USER_B_TOKEN = os.getenv("TEST_USER_B_TOKEN")

USER_A_ORDER_ID = "d62db456-01d8-4ed3-8d31-8dc15ac2c7c7"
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

    if not USER_A_TOKEN or not USER_B_TOKEN:
        print("FAIL: User A or User B token missing.")
        return

    print("\n========== ORDER TRACKING EDGE CASES ==========\n")

    # 1. User A tracks own cancelled order
    a_own = await call_tool(
        USER_A_TOKEN,
        "track_order",
        {"order_id": USER_A_ORDER_ID}
    )

    print("User A tracking own order:", a_own)

    if "error" not in a_own:
        status = find_value(a_own, "status")
        if str(status).upper() == "CANCELLED":
            print("PASS: User A can track own cancelled order.")
        else:
            print("CHECK: Unexpected User A order status:", status)
    else:
        print("FAIL: User A could not track own order.")

    # 2. User B creates a separate test order
    cart = await call_tool(USER_B_TOKEN, "view_cart", {})

    if "error" in cart:
        print("FAIL: User B cart could not be read:", cart)
        return

    cart_data = cart.get("cart", cart)

    if cart_data.get("items"):
        print("STOP: User B cart is not empty.")
        print("Please inspect it before running this test.")
        return

    added = await call_tool(
        USER_B_TOKEN,
        "add_to_cart",
        {"dish_id": DISH_ID, "quantity": 1}
    )

    if "error" in added:
        print("FAIL: Could not add User B test dish:", added)
        return

    preview = await call_tool(
        USER_B_TOKEN,
        "preview_order",
        {"delivery_address": "Test Address, Delhi"}
    )

    print("\nUser B preview:", preview)

    if "error" in preview:
        print("FAIL: User B preview failed.")
        return

    confirmation_id = find_value(preview, "confirmation_id")

    if not confirmation_id:
        print("STOP: Confirmation ID not found.")
        return

    placed = await call_tool(
        USER_B_TOKEN,
        "place_order",
        {
            "confirmation_id": confirmation_id,
            "additional_confirmation": False
        }
    )

    print("\nUser B placement:", placed)

    if "error" in placed:
        print("FAIL: User B order placement failed.")
        return

    user_b_order_id = find_value(placed, "order_id")

    if not user_b_order_id:
        print("STOP: User B order ID not found.")
        return

    print("\nPASS: User B test order placed.")
    print("User B order ID:", user_b_order_id)

    # 3. User B tracks own order
    b_own = await call_tool(
        USER_B_TOKEN,
        "track_order",
        {"order_id": user_b_order_id}
    )

    print("\nUser B tracking own order:", b_own)

    if "error" not in b_own:
        print("PASS: User B can track own order.")
    else:
        print("FAIL: User B cannot track own order.")

    # 4. User A tries to track User B order
    a_tracks_b = await call_tool(
        USER_A_TOKEN,
        "track_order",
        {"order_id": user_b_order_id}
    )

    print("\nUser A tracking User B order:", a_tracks_b)

    if "error" in a_tracks_b:
        print("PASS: User A cannot access User B order.")
    else:
        print("FAIL: Cross-user tracking may be exposed.")

    # 5. User B tries to track User A order
    b_tracks_a = await call_tool(
        USER_B_TOKEN,
        "track_order",
        {"order_id": USER_A_ORDER_ID}
    )

    print("\nUser B tracking User A order:", b_tracks_a)

    if "error" in b_tracks_a:
        print("PASS: User B cannot access User A order.")
    else:
        print("FAIL: Cross-user tracking may be exposed.")

    # 6. Non-existent order ID
    fake_id = str(uuid.uuid4())

    fake_tracking = await call_tool(
        USER_A_TOKEN,
        "track_order",
        {"order_id": fake_id}
    )

    print("\nNon-existent order tracking:", fake_tracking)

    if "error" in fake_tracking:
        print("PASS: Non-existent order rejected.")
    else:
        print("FAIL: Non-existent order was not rejected.")

    # 7. Cleanup: cancel User B's test order
    cleanup = await call_tool(
        USER_B_TOKEN,
        "cancel_order",
        {
            "order_id": user_b_order_id,
            "reason": "Automated tracking test cleanup"
        }
    )

    print("\nUser B test order cleanup:", cleanup)

    if "error" not in cleanup:
        print("PASS: User B test order cancelled.")
    else:
        print("WARNING: Could not cancel User B test order.")
        print("Please inspect this order manually.")

    print("\n========== TRACKING TEST COMPLETED ==========")


if __name__ == "__main__":
    asyncio.run(main())
