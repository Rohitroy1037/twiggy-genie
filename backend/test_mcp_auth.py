
import asyncio

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


MCP_URL = "http://127.0.0.1:8001/mcp"


async def main():

    print("\n========== MCP INVALID TOKEN TEST ==========")

    headers = {
        "Authorization": "Bearer invalid_test_token"
    }

    try:
        async with streamablehttp_client(
            MCP_URL,
            headers=headers
        ) as (read, write, get_session_id):

            async with ClientSession(read, write) as session:

                await session.initialize()

                result = await session.call_tool(
                    "search_restaurants",
                    {
                        "city": "Delhi"
                    }
                )

                print("Tool response:")
                print(result)

    except Exception as error:
        print("Authentication rejected successfully!")
        print("Error:", error)


if __name__ == "__main__":
    asyncio.run(main())
