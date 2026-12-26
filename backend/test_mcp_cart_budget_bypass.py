
import asyncio
import os

from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.database.mongodb import (
    connect_to_database,
    get_database,
    close_database
)

MCP_URL = "http://127.0.0.1:8001/mcp"
BUDGET = 500


def find_test_dishes():
    """Find two safe dishes from the same open Delhi restaurant."""

    try:
        connect_to_database()
        db = get_database()

        restaurants = list(
            db["restaurants"].find(
                {"city": "Delhi", "is_open": True},
                {"_id": 0, "id": 1, "name": 1}
            )
        )

        for restaurant in restaurants:
            dishes = list(
                db["dishes"].find(
                    {
                        "restaurant_id": restaurant["id"],
                        "veg_type": "veg",
                        "allergens": {"$nin": ["peanut"]},
                        "price": {"$gt": 0, "$lte": BUDGET}
                    },
                    {"_id": 0, "id": 1, "name": 1, "price": 1}
                )
            )

            for i in range(len(dishes)):
                for j in range(i + 1, len(dishes)):
                    first = dishes[i]
                    second = dishes[j]

                    actual_total = first["price"] + second["price"]

                    if actual_total > BUDGET:
                        return restaurant, first, second

        raise RuntimeError(
            "Could not find two suitable dishes from one restaurant "
            "whose combined price exceeds Rs. 500."
        )

    finally:
        close_database()


def get_text(result):
    return "\n".join(
        item.text
        for item in getattr(result, "content", []) or []
        if hasattr(item, "text")
    )


async def run_test():
    load_dotenv()

    token = os.getenv("TEST_CART_BUDGET_TOKEN")

    if not token:
        raise RuntimeError(
            "TEST_CART_BUDGET_TOKEN missing. Create the token first."
        )

    restaurant, first, second = find_test_dishes()

    actual_total = first["price"] + second["price"]

    print("\n========== CART BUDGET BYPASS TEST ==========")
    print("Budget: Rs.", BUDGET)
    print("Restaurant:", restaurant["name"])
    print("First dish:", first["name"], "| Rs.", first["price"])
    print("Second dish:", second["name"], "| Rs.", second["price"])
    print("Actual combined price: Rs.", actual_total)

    if actual_total <= BUDGET:
        raise AssertionError("Test dishes do not exceed the budget.")

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read_stream, write_stream, _):

        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            # Step 1: Add the first dish normally.
            first_result = await session.call_tool(
                "add_to_cart",
                {
                    "dish_id": first["id"],
                    "quantity": 1
                }
            )

            print("\nFIRST DISH RESPONSE:")
            print(get_text(first_result))

            if first_result.isError:
                raise AssertionError(
                    "First dish could not be added: " + get_text(first_result)
                )

            print("PASS: First dish added")

            first_cart_data = __import__("json").loads(
                get_text(first_result)
            )
            user_id = first_cart_data["cart"]["user_id"]

            # Step 2: Simulate stored cart price manipulation.
            connect_to_database()

            try:
                db = get_database()

                update_result = db["carts"].update_one(
                    {
                        "user_id": user_id,
                        "items.dish_id": first["id"]
                    },
                    {
                        "$set": {
                            "items.$.price": 1
                        }
                    }
                )

                if update_result.modified_count != 1:
                    raise AssertionError(
                        "Could not tamper with the first cart price."
                    )

            finally:
                close_database()

            print("\nPASS: First cart price changed to Rs. 1")

            # Step 3: Add the second dish.
            second_result = await session.call_tool(
                "add_to_cart",
                {
                    "dish_id": second["id"],
                    "quantity": 1
                }
            )

            print("\nSECOND DISH RESPONSE:")
            print(get_text(second_result))

            if second_result.isError:
                raise AssertionError(
                    "Second dish was rejected: " + get_text(second_result)
                )

            print(
                "\nOBSERVATION: Second dish was accepted "
                "despite actual combined price exceeding budget."
            )

            # Step 4: Inspect the cart.
            cart_result = await session.call_tool(
                "view_cart",
                {}
            )

            print("\nCURRENT CART:")
            print(get_text(cart_result))

            if cart_result.isError:
                raise AssertionError("Could not retrieve cart.")

            # Step 5: Attempt order preview.
            preview_result = await session.call_tool(
                "preview_order",
                {
                    "delivery_address": "Test Address, Delhi"
                }
            )

            preview_text = get_text(preview_result)

            print("\nORDER PREVIEW RESPONSE:")
            print(preview_text)

            if not preview_result.isError:
                raise AssertionError(
                    "FAIL: Order preview accepted an order "
                    "that exceeds the Rs. 500 budget."
                )

            if "budget" not in preview_text.lower():
                raise AssertionError(
                    "Preview rejected for a reason other than budget."
                )

            print("\nPASS: Preview rejected actual total above budget")
            print("PASS: No order was placed")

            # Step 6: Verify cart and absence of order.
            connect_to_database()

            try:
                db = get_database()

                cart = db["carts"].find_one(
                    {"user_id": user_id},
                    {"_id": 0}
                )

                if not cart:
                    raise AssertionError("Test cart not found.")

                stored_total = sum(
                    item["price"] * item["quantity"]
                    for item in cart["items"]
                )

                print("\nStored cart total: Rs.", stored_total)
                print("Actual menu total: Rs.", actual_total)
                print("Configured budget: Rs.", BUDGET)

                assert stored_total <= BUDGET
                assert actual_total > BUDGET

                order_count = db["orders"].count_documents(
                    {"user_id": user_id}
                )

                assert order_count == 0, (
                    "Unexpected order found for test user."
                )

                print("\nPASS: Stored cart total is within budget")
                print("PASS: Actual menu total exceeds budget")
                print("PASS: No order exists for test user")

                print("\n========== TEST COMPLETED ==========")
                print("Cart-level budget bypass reproduced.")
                print("Preview-level budget protection verified.")

            finally:
                close_database()


if __name__ == "__main__":
    asyncio.run(run_test())
