import os
import json
import asyncio

from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

load_dotenv()

JWT_TOKEN = os.getenv("TEST_PEANUT_TOKEN")
MCP_URL = "http://127.0.0.1:8001/mcp"


async def main():

    if not JWT_TOKEN:
        raise ValueError("TEST_PEANUT_TOKEN is missing from .env")

    headers = {
        "Authorization": f"Bearer {JWT_TOKEN}"
    }

    max_price = 300

    print("\n========== MCP PRICE FILTER TEST ==========")
    print("Maximum Price:", max_price)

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
                "get_menu",
                {
                    "restaurant_id": "R009",
                    "max_price": max_price
                }
            )

            for content in result.content:

                if content.type == "text":

                    data = json.loads(content.text)
                    dishes = data.get("dishes", [])

                    print("\nTotal Returned Dishes:", len(dishes))

                    print("\nReturned Dishes:")

                    for dish in dishes:
                        print(
                            dish["name"],
                            "- Rs.",
                            dish["price"]
                        )

                    price_violations = [
                        dish
                        for dish in dishes
                        if dish["price"] > max_price
                    ]

                    print("\nPrice Violations:", len(price_violations))

                    if not price_violations:
                        print("PASS: Price filter working!")
                    else:
                        print("FAIL: Expensive dishes returned!")

    print("\n========== TEST COMPLETED ==========")


if __name__ == "__main__":
    asyncio.run(main())