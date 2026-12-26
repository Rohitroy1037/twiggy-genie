import asyncio
import os
import json
from pathlib import Path
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

TOKEN = os.getenv("TEST_USER_TOKEN")
URL = "http://127.0.0.1:8001/mcp"

async def main():
    if not TOKEN:
        print("FAIL: TEST_USER_TOKEN missing")
        return

    async with streamablehttp_client(
        URL, headers={"Authorization": f"Bearer {TOKEN}"}
    ) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()

            result = await session.call_tool("view_cart", {})
            print("Current cart:", result.content)

            result = await session.call_tool(
                "add_to_cart",
                {"dish_id": "D0051", "quantity": 0}
            )
            print("Removal response:", result.content)

            result = await session.call_tool("view_cart", {})
            print("Final cart:", result.content)

asyncio.run(main())
