
import os
import asyncio
from dotenv import load_dotenv
from app.services.genie_agent import run_genie_agent

load_dotenv()

JWT_TOKEN = os.getenv("TEST_PEANUT_TOKEN")


async def main():

    if not JWT_TOKEN:
        raise ValueError("TEST_PEANUT_TOKEN is missing from .env")

    user_message = (
        "Preview my current cart for delivery at "
        "Test Delivery Address, Delhi. "
        "Do not place the order."
    )

    print("\n========== GENIE ORDER PREVIEW TEST ==========")
    print("\nUser:", user_message)

    result = await run_genie_agent(
        user_message=user_message,
        jwt_token=JWT_TOKEN
    )

    print("\n========== GENIE REPLY ==========")
    print(result.get("reply"))

    print("\n========== CONVERSATION DEBUG ==========")

    for message in result.get("history", []):

        print("\nRole:", message.get("role"))

        if message.get("content"):
            print("Content:", message.get("content"))

        if message.get("tool_calls"):
            print("Tool Calls:", message.get("tool_calls"))

        if message.get("tool_call_id"):
            print("Tool Call ID:", message.get("tool_call_id"))


if __name__ == "__main__":
    asyncio.run(main())
