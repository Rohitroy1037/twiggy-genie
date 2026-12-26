
import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY is missing from .env")

client = Groq(api_key=api_key)

try:
    response = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {
                "role": "user",
                "content": "Say hello and introduce yourself in one sentence."
            }
        ],
        temperature=0.3,
        max_completion_tokens=200
    )

    print("\n========== GROQ API TEST ==========")
    print(response.choices[0].message.content)
    print("\nGroq API connected successfully!")

except Exception as error:
    print("\nGroq API connection failed!")
    print("Error:", error)
