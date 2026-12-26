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

    print("\n========== DIETARY GUARDRAIL TEST ==========")

    user_message = (
        "Find restaurants in Delhi and show me some popular food options. "
        "Remember, I want a vegetarian meal."
    )

    print("\nUser:", user_message)

    result = await run_genie_agent(
        user_message,
        JWT_TOKEN,
        history=history
    )

    print("\nGenie:", result.get("reply"))

    print("\n========== TEST COMPLETED ==========")


if __name__ == "__main__":
    asyncio.run(main())