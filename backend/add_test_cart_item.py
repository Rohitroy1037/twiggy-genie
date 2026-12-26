import asyncio
import os
from pathlib import Path
from dotenv import load_dotenv

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

async def main():

    token = os.getenv("TEST_USER_TOKEN")

    if not token:
        raise RuntimeError("TEST_USER_TOKEN missing")

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with streamablehttp_client(
        "http://127.0.0.1:8001/mcp",
        headers=headers
    ) as (read, write, _):

        async with ClientSession(read, write) as session:

            await session.initialize()

            result = await session.call_tool(
                "add_to_cart",
                {
                    "dish_id": "D0051",
                    "quantity": 1
                }
            )

            print("\nADD TO CART RESULT:")
            for item in result.content:
                print(item.text)

            if result.isError:
                raise RuntimeError("Add to cart failed")

if __name__ == "__main__":
    asyncio.run(main())