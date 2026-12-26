
import os
import jwt

from dotenv import load_dotenv
from fastapi import HTTPException

from app.database.mongodb import get_database


load_dotenv()

JWT_SECRET = os.getenv("JWT_SECRET")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")


def get_mcp_user(ctx):

    request = ctx.request_context.request

    if request is None:
        raise ValueError("HTTP request context is unavailable")

    authorization = request.headers.get("authorization")

    if not authorization or not authorization.startswith("Bearer "):
        raise ValueError("Bearer token is required")

    token = authorization.split(" ", 1)[1].strip()

    if not JWT_SECRET:
        raise ValueError("JWT_SECRET is missing from .env")

    try:
        payload = jwt.decode(
            token,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM]
        )

        user_id = payload.get("sub")

        if not user_id:
            raise ValueError("Invalid token")

        db = get_database()

        user = db["users"].find_one(
            {"user_id": user_id},
            {"_id": 0}
        )

        if not user:
            raise ValueError("User not found")

        return user

    except jwt.ExpiredSignatureError:
        raise ValueError("Token expired")

    except jwt.InvalidTokenError:
        raise ValueError("Invalid token")
