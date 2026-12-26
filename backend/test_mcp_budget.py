
import os
import asyncio

from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

load_dotenv()

JWT_TOKEN = os.getenv("TEST_BUDGET_TOKEN")
MCP_URL = "http://127.0.0.1:8001/mcp"


async def main():

    if not JWT_TOKEN:
        raise ValueError("TEST_BUDGET_TOKEN is missing from .env")

    headers = {
        "Authorization": f"Bearer {JWT_TOKEN}"
    }

    print("\n========== MCP BUDGET GUARDRAIL TEST ==========")
    print("User Budget: Rs. 500")
    print("Dish: Jeera Rice")
    print("Dish Price: Rs. 231")
    print("Requested Quantity: 3")
    print("Expected Cart Total: Rs. 693")

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read_stream, write_stream, get_session_id):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            result = await session.call_tool(
                "add_to_cart",
                {
                    "dish_id": "D0805",
                    "quantity": 3
                }
            )

            print("\n========== MCP RESPONSE ==========")

            for content in result.content:
                if content.type == "text":
                    print(content.text)

            if result.isError:
                print("\nPASS: Budget violation was rejected!")
            else:
                print("\nChecking returned cart...")

                print(
                    "FAIL: MCP did not report a tool error. "
                    "We need to inspect the cart response."
                )

    print("\n========== TEST COMPLETED ==========")


if __name__ == "__main__":
    asyncio.run(main())
