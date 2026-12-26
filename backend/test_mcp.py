
import asyncio
import os

from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

load_dotenv()

MCP_URL = "http://127.0.0.1:8001/mcp"
TEST_JWT_TOKEN = os.getenv("TEST_JWT_TOKEN")

EXPECTED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order"
}


async def main():

    if not TEST_JWT_TOKEN:
        raise ValueError(
            "TEST_JWT_TOKEN missing. Generate it using /api/eval/token."
        )

    headers = {
        "Authorization": f"Bearer {TEST_JWT_TOKEN}"
    }

    print("\n========== MCP CONNECTION TEST ==========")

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read, write, get_session_id):

        async with ClientSession(read, write) as session:

            await session.initialize()

            print("MCP connection: SUCCESS")

            print("\n========== AVAILABLE MCP TOOLS ==========")

            tools_result = await session.list_tools()

            actual_tools = {
                tool.name for tool in tools_result.tools
            }

            for tool in sorted(actual_tools):
                print("PASS:", tool)

            print("\n========== TOOL VALIDATION ==========")

            if actual_tools == EXPECTED_TOOLS:
                print("PASS: Exactly 8 required MCP tools are available.")
            else:
                missing = EXPECTED_TOOLS - actual_tools
                extra = actual_tools - EXPECTED_TOOLS

                print("FAIL: MCP tool list does not match requirements.")
                print("Missing tools:", missing)
                print("Unexpected tools:", extra)

                raise AssertionError("MCP tool validation failed")

            print("\n========== FINAL RESULT ==========")
            print("PASS: MCP connection and tool validation successful.")
            print("No order was placed or cancelled.")


if __name__ == "__main__":
    asyncio.run(main())
