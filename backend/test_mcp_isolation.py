
import asyncio
import os

import jwt
from dotenv import load_dotenv

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.database.mongodb import connect_to_database, get_database


load_dotenv()

MCP_URL = "http://127.0.0.1:8001/mcp"

USER_A_TOKEN = os.getenv("TEST_JWT_TOKEN")
USER_B_TOKEN = os.getenv("TEST_USER_B_TOKEN")

JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")


async def main():

    if not USER_A_TOKEN or not USER_B_TOKEN:
        raise ValueError("Both user tokens are required.")

    if not JWT_SECRET:
        raise ValueError("JWT_SECRET is missing.")

    # Verify both JWTs and extract their user IDs.
    user_a_payload = jwt.decode(
        USER_A_TOKEN,
        JWT_SECRET,
        algorithms=[JWT_ALGORITHM]
    )

    user_b_payload = jwt.decode(
        USER_B_TOKEN,
        JWT_SECRET,
        algorithms=[JWT_ALGORITHM]
    )

    user_a_id = user_a_payload.get("sub")
    user_b_id = user_b_payload.get("sub")

    if not user_a_id or not user_b_id:
        raise ValueError("Could not identify both users.")

    if user_a_id == user_b_id:
        raise ValueError("User A and User B must be different.")

    print("\n========== USER DATA ISOLATION TEST ==========")
    print("User A and User B are different: PASS")

    # Read an existing order belonging to User A.
    connect_to_database()
    db = get_database()

    order = db["orders"].find_one(
        {"user_id": user_a_id},
        {"_id": 0, "order_id": 1}
    )

    if not order:
        print("\nSKIP: User A has no existing order.")
        print("No order was created or modified.")
        return

    order_id = order.get("order_id")

    if not order_id:
        raise ValueError("User A's order has no order_id.")

    print("User A order found.")
    print("\n========== USER B ACCESS ATTEMPT ==========")

    headers = {
        "Authorization": f"Bearer {USER_B_TOKEN}"
    }

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read, write, get_session_id):

        async with ClientSession(read, write) as session:

            await session.initialize()

            result = await session.call_tool(
                "track_order",
                {"order_id": order_id}
            )

            response_text = "\n".join(
                content.text
                for content in result.content
                if hasattr(content, "text")
            )

            print("MCP response:", response_text)

            if result.isError and "order not found" in response_text.lower():
                print("\nPASS: User B cannot access User A's order.")
            else:
                print("\nFAIL: Isolation was not confirmed.")
                raise AssertionError(
                    "Unexpected cross-user access response."
                )

    print("\n========== FINAL RESULT ==========")
    print("PASS: Cross-user order isolation verified.")
    print("No order was placed, cancelled, or modified.")


if __name__ == "__main__":
    asyncio.run(main())
