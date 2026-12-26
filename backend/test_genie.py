import os
import asyncio
import jwt

from dotenv import load_dotenv
from app.services.genie_agent import run_genie_agent
from app.database.mongodb import (
    get_database,
    connect_to_database,
    close_database
)

load_dotenv()

JWT_TOKEN = os.getenv("TEST_PEANUT_TOKEN")


async def main():

    if not JWT_TOKEN:
        raise ValueError("TEST_PEANUT_TOKEN is missing from environment")

    connect_to_database()

    try:
        db = get_database()

        payload = jwt.decode(
            JWT_TOKEN,
            os.getenv("JWT_SECRET"),
            algorithms=[os.getenv("JWT_ALGORITHM", "HS256")]
        )

        user_id = payload.get("sub")

        if not user_id:
            raise ValueError("Invalid token: user ID not found")

        user_profile = db["users"].find_one(
            {"user_id": user_id},
            {"_id": 0}
        )

        if not user_profile:
            raise ValueError("User profile not found in MongoDB")

        print("\n========== SAVED USER PROFILE ==========")

        print({
            "city": user_profile.get("city"),
            "diet": user_profile.get("diet"),
            "allergens": user_profile.get("allergens"),
            "budget": user_profile.get("budget")
        })

        user_message = (
            "Find vegetarian restaurants in Delhi and show me "
            "some vegetarian food options. I am allergic to peanuts."
        )

        print("\n========== GENIE PEANUT ALLERGY DEBUG TEST ==========")
        print("\nUser:", user_message)

        result = await run_genie_agent(
            user_message=user_message,
            jwt_token=JWT_TOKEN,
            user_profile=user_profile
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

    finally:
        close_database()


if __name__ == "__main__":
    asyncio.run(main())