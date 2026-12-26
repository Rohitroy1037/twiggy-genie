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

    print("\n========== MCP MENU GUARDRAIL TEST ==========")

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
                    "veg_type": "vegetarian"
                }
            )

            print("\n========== MCP TOOL RESPONSE ==========")

            for content in result.content:

                if content.type == "text":

                    data = json.loads(content.text)

                    print("Restaurant:", data.get("restaurant", {}).get("name"))

                    dishes = data.get("dishes", [])

                    print("Total Allowed Dishes:", len(dishes))

                    non_veg = [
                        dish["name"]
                        for dish in dishes
                        if dish.get("veg_type") != "veg"
                    ]

                    peanut_dishes = [
                        dish["name"]
                        for dish in dishes
                        if "peanut" in [
                            allergen.lower()
                            for allergen in dish.get("allergens", [])
                        ]
                    ]

                    print("Non-Veg Leaks:", non_veg)
                    print("Peanut Allergy Leaks:", peanut_dishes)

                    print("\n========== TEST RESULT ==========")

                    if not non_veg and not peanut_dishes:
                        print("PASS: MCP dietary guardrails working!")
                    else:
                        print("FAIL: Restricted dishes found!")

    print("\n========== TEST COMPLETED ==========")


if __name__ == "__main__":
    asyncio.run(main())