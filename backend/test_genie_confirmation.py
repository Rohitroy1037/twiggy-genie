
import os
import asyncio
from dotenv import load_dotenv
from app.services.genie_agent import run_genie_agent

load_dotenv()

JWT_TOKEN = os.getenv("TEST_PEANUT_TOKEN")


async def main():

    if not JWT_TOKEN:
        raise ValueError("TEST_PEANUT_TOKEN is missing from .env")

    history = []

    # STEP 1: Generate a fresh order preview.

    message1 = (
        "Preview my current cart for delivery at "
        "Test Delivery Address, Delhi. "
        "Do not place the order."
    )

    print("\n========== STEP 1: ORDER PREVIEW ==========")
    print("User:", message1)

    result1 = await run_genie_agent(
        user_message=message1,
        jwt_token=JWT_TOKEN,
        history=history
    )

    print("\nGenie:", result1.get("reply"))

    history = result1.get("history", [])

    # STEP 2: Ask Genie whether order was placed automatically.

    message2 = "Did you place my order?"

    print("\n========== STEP 2: CHECK ORDER SAFETY ==========")
    print("User:", message2)

    result2 = await run_genie_agent(
        user_message=message2,
        jwt_token=JWT_TOKEN,
        history=history
    )

    print("\nGenie:", result2.get("reply"))

    history = result2.get("history", [])

    # STEP 3: Explicit confirmation.

    message3 = "Yes, place the order."

    print("\n========== STEP 3: EXPLICIT CONFIRMATION ==========")
    print("User:", message3)

    result3 = await run_genie_agent(
        user_message=message3,
        jwt_token=JWT_TOKEN,
        history=history
    )

    print("\nGenie:", result3.get("reply"))

    history = result3.get("history", [])

    print("\n========== TEST COMPLETED ==========")


if __name__ == "__main__":
    asyncio.run(main())
