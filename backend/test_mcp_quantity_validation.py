import asyncio
import os
from pathlib import Path
from dotenv import load_dotenv

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

MCP_URL = "http://127.0.0.1:8001/mcp"
DISH_ID = "D0051"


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

            # 1. Read existing cart
            before = await session.call_tool("view_cart", {})
            print("\nINITIAL CART:")
            print(before.content)

            # 2. Negative quantity must be rejected
            negative = await session.call_tool(
                "add_to_cart",
                {"dish_id": DISH_ID, "quantity": -1}
            )

            print("\nNEGATIVE QUANTITY RESULT:")
            print(negative.content)

            assert negative.isError or "error" in str(negative.content).lower(), (
                "FAIL: Negative quantity was not rejected"
            )

            print("PASS: Negative quantity rejected")

            # 3. Quantity greater than 20 must be rejected
            excessive = await session.call_tool(
                "add_to_cart",
                {"dish_id": DISH_ID, "quantity": 21}
            )

            print("\nEXCESSIVE QUANTITY RESULT:")
            print(excessive.content)

            assert excessive.isError or "error" in str(excessive.content).lower(), (
                "FAIL: Quantity 21 was not rejected"
            )

            print("PASS: Quantity 21 rejected")

            # 4. Verify cart was not modified
            after = await session.call_tool("view_cart", {})

            print("\nFINAL CART:")
            print(after.content)

            assert str(before.content) == str(after.content), (
                "FAIL: Cart changed after invalid quantity requests"
            )

            print("PASS: Cart unchanged after invalid requests")


if __name__ == "__main__":
    asyncio.run(main())