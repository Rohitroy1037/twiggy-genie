import asyncio
import os
import json
import uuid
from pathlib import Path
from datetime import datetime, timezone, timedelta

from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from app.database.mongodb import get_database, connect_to_database

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

MCP_URL = "http://127.0.0.1:8001/mcp"
TOKEN_A = os.getenv("TEST_USER_TOKEN")
TOKEN_B = os.getenv("TEST_USER_B_TOKEN")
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

    if not TOKEN_A or not TOKEN_B:
        print("FAIL: User A or User B token missing.")
        return

    print("\n========== CONFIRMATION SECURITY TEST ==========\n")

    # 1. Verify both carts are empty
    for label, token in [("User A", TOKEN_A), ("User B", TOKEN_B)]:
        cart = await call_tool(token, "view_cart", {})

        if "error" in cart:
            print("FAIL:", label, "cart could not be read.")
            return

        cart_data = cart.get("cart", cart)

        if cart_data.get("items"):
            print("STOP:", label, "cart is not empty.")
            print("Please inspect it before continuing.")
            return

    print("PASS: Both test carts are empty.")

    # 2. Add one dish to both carts
    for label, token in [("User A", TOKEN_A), ("User B", TOKEN_B)]:
        added = await call_tool(
            token,
            "add_to_cart",
            {"dish_id": DISH_ID, "quantity": 1}
        )

        if "error" in added:
            print("FAIL:", label, "could not add test dish:", added)
            return

    print("PASS: Test dish added to both carts.")

    # 3. Generate two confirmations for User A
    preview_a1 = await call_tool(
        TOKEN_A, "preview_order",
        {"delivery_address": "Test Address, Delhi"}
    )

    preview_a2 = await call_tool(
        TOKEN_A, "preview_order",
        {"delivery_address": "Test Address, Delhi"}
    )

    if "error" in preview_a1 or "error" in preview_a2:
        print("FAIL: User A preview generation failed.")
        print(preview_a1, preview_a2)
        return

    confirmation_a1 = find_value(preview_a1, "confirmation_id")
    confirmation_a2 = find_value(preview_a2, "confirmation_id")

    if not confirmation_a1 or not confirmation_a2:
        print("FAIL: User A confirmation IDs missing.")
        return

    print("PASS: User A confirmations generated.")

    # 4. Generate confirmation for User B
    preview_b = await call_tool(
        TOKEN_B, "preview_order",
        {"delivery_address": "Test Address, Delhi"}
    )

    if "error" in preview_b:
        print("FAIL: User B preview failed:", preview_b)
        return

    confirmation_b = find_value(preview_b, "confirmation_id")

    if not confirmation_b:
        print("FAIL: User B confirmation ID missing.")
        return

    print("PASS: User B confirmation generated.")

    # 5. User B attempts to use User A confirmation
    cross_user = await call_tool(
        TOKEN_B,
        "place_order",
        {
            "confirmation_id": confirmation_a1,
            "additional_confirmation": False
        }
    )

    print("\nCross-user confirmation attempt:", cross_user)

    if "error" in cross_user:
        print("PASS: User B cannot use User A confirmation.")
    else:
        print("FAIL: Cross-user confirmation was accepted.")

    # 6. User A uses own confirmation
    placed_a = await call_tool(
        TOKEN_A,
        "place_order",
        {
            "confirmation_id": confirmation_a1,
            "additional_confirmation": False
        }
    )

    print("\nUser A placement:", placed_a)

    order_a = find_value(placed_a, "order_id")

    if "error" in placed_a or not order_a:
        print("FAIL: User A could not place order.")
        return

    print("PASS: User A own confirmation accepted.")

    # 7. Reuse User A confirmation
    reused_a = await call_tool(
        TOKEN_A,
        "place_order",
        {
            "confirmation_id": confirmation_a1,
            "additional_confirmation": False
        }
    )

    print("\nReused confirmation response:", reused_a)

    if "error" in reused_a:
        print("PASS: Reused confirmation rejected.")
    else:
        print("FAIL: Reused confirmation was accepted.")

    # 8. Force expiry of User A's second test confirmation
    connect_to_database()
    db = get_database()

    past_time = datetime.now(timezone.utc) - timedelta(minutes=1)

    update = db["order_confirmations"].update_one(
        {"confirmation_id": confirmation_a2},
        {"$set": {"expires_at": past_time}}
    )

    if update.matched_count != 1:
        print("FAIL: Could not locate confirmation for expiry test.")
        print("Matched records:", update.matched_count)
        return

    print("\nPASS: Test confirmation expiry updated in MongoDB.")

    expired = await call_tool(
        TOKEN_A,
        "place_order",
        {
            "confirmation_id": confirmation_a2,
            "additional_confirmation": False
        }
    )

    print("Expired confirmation response:", expired)

    if "error" in expired:
        print("PASS: Expired confirmation rejected.")
    else:
        print("FAIL: Expired confirmation was accepted.")

    # 9. Invalid random confirmation
    invalid_id = str(uuid.uuid4())

    invalid = await call_tool(
        TOKEN_A,
        "place_order",
        {
            "confirmation_id": invalid_id,
            "additional_confirmation": False
        }
    )

    print("\nInvalid confirmation response:", invalid)

    if "error" in invalid:
        print("PASS: Invalid confirmation rejected.")
    else:
        print("FAIL: Invalid confirmation was accepted.")

    # 10. User B uses own confirmation
    placed_b = await call_tool(
        TOKEN_B,
        "place_order",
        {
            "confirmation_id": confirmation_b,
            "additional_confirmation": False
        }
    )

    print("\nUser B placement:", placed_b)

    order_b = find_value(placed_b, "order_id")

    if "error" in placed_b or not order_b:
        print("FAIL: User B own confirmation failed.")
    else:
        print("PASS: User B own confirmation accepted.")

        # Reuse User B confirmation
        reused_b = await call_tool(
            TOKEN_B,
            "place_order",
            {
                "confirmation_id": confirmation_b,
                "additional_confirmation": False
            }
        )

        print("\nUser B reused confirmation:", reused_b)

        if "error" in reused_b:
            print("PASS: User B reused confirmation rejected.")
        else:
            print("FAIL: User B reused confirmation accepted.")

    # 11. Cleanup successfully placed test orders
    for label, token, order_id in [
        ("User A", TOKEN_A, order_a),
        ("User B", TOKEN_B, order_b)
    ]:
        if order_id:
            result = await call_tool(
                token,
                "cancel_order",
                {
                    "order_id": order_id,
                    "reason": "Confirmation security test cleanup"
                }
            )

            print(f"\n{label} cleanup:", result)

            if "error" not in result:
                print("PASS:", label, "test order cancelled.")
            else:
                print("WARNING:", label, "test order needs inspection.")

    print("\n========== CONFIRMATION TEST COMPLETED ==========")


if __name__ == "__main__":
    asyncio.run(main())
