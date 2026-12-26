import os
from dotenv import load_dotenv

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.database.mongodb import (
    connect_to_database,
    get_database,
    close_database
)

load_dotenv()

MCP_URL = os.getenv("MCP_URL", "http://127.0.0.1:8001/mcp")

USER_ID = "f28d21f3-2877-4441-852d-dc69d110a724"
DISH_ID = "D0051"


async def main():

    token = os.getenv("TEST_USER_TOKEN")

    if not token:
        raise RuntimeError("TEST_USER_TOKEN environment variable missing")

    connect_to_database()
    db = get_database()

    dish = db["dishes"].find_one({"id": DISH_ID})

    assert dish, "Test dish not found"

    actual_price = dish["price"]

    print("Actual database price:", actual_price)

    headers = {"Authorization": f"Bearer {token}"}

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read_stream, write_stream, _):

        async with ClientSession(read_stream, write_stream) as session:

            await session.initialize()

            # Step 1: Read current cart
            result = await session.call_tool("view_cart", {})

            print("Initial cart:", result.content)

            # Step 2: Tamper stored cart price
            update = db["carts"].update_one(
                {
                    "user_id": USER_ID,
                    "items.dish_id": DISH_ID
                },
                {
                    "$set": {
                        "items.$.price": 1
                    }
                }
            )

            assert update.modified_count == 1, (
                "Could not tamper cart price. "
                "Verify that this user has the selected dish in cart."
            )

            print("PASS - Stored cart price changed to Rs. 1")

            # Step 3: Call view_cart again
            result = await session.call_tool("view_cart", {})

            assert not result.isError, result.content

            print("Tampered cart response:", result.content)

            response_text = str(result.content)

            # Step 4: Verify authoritative price
            assert str(actual_price) in response_text, (
                "Actual database price not found in view_cart response"
            )

            assert '"price": 1' not in response_text, (
                "Cart exposed tampered price"
            )

            print("PASS - view_cart returns authoritative database price")

    close_database()


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())