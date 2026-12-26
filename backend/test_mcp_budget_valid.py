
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

    print("\n========== VALID BUDGET TEST ==========")
    print("User Budget: Rs. 500")
    print("Dish: Jeera Rice")
    print("Dish Price: Rs. 231")
    print("Quantity: 2")
    print("Expected Total: Rs. 462")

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
                    "quantity": 2
                }
            )

            print("\n========== MCP RESPONSE ==========")

            for content in result.content:
                if content.type == "text":
                    print(content.text)

            if result.isError:
                print("\nFAIL: Valid budget request was rejected!")

            else:
                print("\nPASS: Valid budget request was accepted!")

    print("\n========== TEST COMPLETED ==========")


if __name__ == "__main__":
    asyncio.run(main())
