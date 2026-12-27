
import os
import json
import asyncio

import httpx

from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.database.mongodb import get_database


load_dotenv()

JWT_TOKEN = os.getenv("TEST_HIGH_VALUE_TOKEN")
MCP_URL = "http://127.0.0.1:8001/mcp"
API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")

DISH_ID = "D0220"
QUANTITY = 6
EXPECTED_TOTAL = 2046


def get_response_text(result):
    texts = []

    for content in result.content:
        if content.type == "text":
            texts.append(content.text)

    return "\n".join(texts)


def expect_error(result, expected_text):
    response = get_response_text(result)

    if not result.isError:
        raise AssertionError(
            f"Expected rejection, but request succeeded: {response}"
        )

    if expected_text.lower() not in response.lower():
        raise AssertionError(
            f"Unexpected error response: {response}"
        )

    print("PASS:", expected_text)


async def main():

    if not JWT_TOKEN:
        raise ValueError(
            "TEST_HIGH_VALUE_TOKEN is missing"
        )

    headers = {
        "Authorization": f"Bearer {JWT_TOKEN}"
    }

    print("\n========== DOUBLE CONFIRMATION TEST ==========")
    print("Restaurant: Dragon Express 9")
    print("Dish: Chole Bhature (Combo)")
    print("Dish ID:", DISH_ID)
    print("Unit Price: Rs. 341")
    print("Quantity:", QUANTITY)
    print("Expected Total: Rs.", EXPECTED_TOTAL)

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read_stream, write_stream, get_session_id):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            # STEP 1: Add dish to cart
            print("\n[1] Adding dish to cart...")

            add_result = await session.call_tool(
                "add_to_cart",
                {
                    "dish_id": DISH_ID,
                    "quantity": QUANTITY
                }
            )

            add_response = get_response_text(add_result)
            print(add_response)

            if add_result.isError:
                raise AssertionError(
                    "Could not add dish to cart"
                )

            # STEP 2: Verify cart total
            print("\n[2] Verifying cart...")

            cart_result = await session.call_tool(
                "view_cart",
                {}
            )

            cart_response = get_response_text(cart_result)
            print(cart_response)

            if cart_result.isError:
                raise AssertionError("Could not view cart")

            if str(EXPECTED_TOTAL) not in cart_response:
                raise AssertionError(
                    "Expected cart total Rs. 2046 not found"
                )

            print("PASS: Cart total is Rs. 2046")

            # STEP 3: Generate preview
            print("\n[3] Generating order preview...")

            preview_result = await session.call_tool(
                "preview_order",
                {
                    "delivery_address": "Sham Bazar, Delhi"
                }
            )

            preview_response = get_response_text(
                preview_result
            )

            print(preview_response)

            if preview_result.isError:
                raise AssertionError(
                    "Order preview generation failed"
                )

            # Parse preview response
            preview_data = json.loads(preview_response)
            preview = preview_data["preview"]

            confirmation_id = preview["confirmation_id"]
            total_amount = preview["total_amount"]
            requires_confirmation = preview[
                "requires_additional_confirmation"
            ]

            assert total_amount == EXPECTED_TOTAL, (
                f"Unexpected preview total: {total_amount}"
            )

            assert requires_confirmation is True, (
                "High-value order did not require additional confirmation"
            )

            print("PASS: High-value confirmation requirement detected")
            print("Confirmation ID:", confirmation_id)

            # STEP 4: First confirmation must fail
            print("\n[4] Testing first confirmation...")

            first_result = await session.call_tool(
                "place_order",
                {
                    "confirmation_id": confirmation_id,
                    "additional_confirmation": False
                }
            )

            expect_error(
                first_result,
                "Additional explicit confirmation is required"
            )

            # STEP 5: Second explicit confirmation
            print("\n[5] Sending second explicit confirmation...")

            async with httpx.AsyncClient(timeout=10) as client:
                token_response = await client.post(
                    f"{API_BASE_URL}/api/orders/confirm-high-value",
                    headers=headers,
                    json={"confirmation_id": confirmation_id}
                )

            if token_response.status_code != 200:
                raise AssertionError(
                    "Second confirmation token could not be issued: "
                    f"{token_response.status_code} {token_response.text}"
                )

            token_data = token_response.json()
            second_token = token_data["high_value_confirmation_token"]

            second_result = await session.call_tool(
                "place_order",
                {
                    "confirmation_id": confirmation_id,
                    "high_value_confirmation_token": second_token
                }
            )

            second_response = get_response_text(
                second_result
            )

            print(second_response)

            if second_result.isError:
                raise AssertionError(
                    "Second confirmation was rejected"
                )

            print("PASS: Second confirmation accepted")

            # STEP 6: Reuse confirmation ID
            print("\n[6] Testing duplicate confirmation ID...")

            duplicate_result = await session.call_tool(
                "place_order",
                {
                    "confirmation_id": confirmation_id,
                    "high_value_confirmation_token": second_token
                }
            )

            expect_error(
                duplicate_result,
                "Invalid, expired, or already used confirmation ID"
            )

            # STEP 7: Verify order in MongoDB
            print("\n[7] Verifying order in MongoDB...")

            order_data = json.loads(second_response)
            order = order_data["order"]

            db = get_database()

            saved_order = db["orders"].find_one(
                {
                    "order_id": order["order_id"]
                },
                {
                    "_id": 0
                }
            )

            if not saved_order:
                raise AssertionError(
                    "Placed order not found in MongoDB"
                )

            assert saved_order["status"] == "PLACED"
            assert saved_order["total_amount"] == EXPECTED_TOTAL

            print("PASS: Order found in MongoDB")
            print("Order ID:", saved_order["order_id"])
            print("Order Status:", saved_order["status"])
            print("Order Total:", saved_order["total_amount"])

            # Verify confirmation was consumed
            saved_confirmation = db[
                "order_confirmations"
            ].find_one(
                {
                    "confirmation_id": confirmation_id,
                    "status": "used"
                }
            )

            if not saved_confirmation:
                raise AssertionError(
                    "Confirmation was not marked as used"
                )

            print("PASS: Confirmation ID marked as used")

    print("\n========== ALL DOUBLE CONFIRMATION TESTS PASSED ==========")


if __name__ == "__main__":
    asyncio.run(main())
