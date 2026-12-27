import json
import logging
import re
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from app.database.mongodb import get_database
from app.services.genie_agent import run_genie_agent, get_pending_preview
from app.utils.dependencies import get_current_user, security


router = APIRouter()
logger = logging.getLogger("twiggy_genie")

MAX_HISTORY_MESSAGES = 30


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    session_id: str | None = Field(default=None, max_length=64)


def trim_history(history: list):
    """Keep recent messages, always starting at a user message so a
    tool result is never separated from its tool call."""

    history = [m for m in history if m.get("role") != "system"]

    start = max(0, len(history) - MAX_HISTORY_MESSAGES)

    while start < len(history) and history[start].get("role") != "user":
        start += 1

    return history[start:]


def parse_tool_calls(messages: list):
    calls = []

    for message in messages:
        if message.get("role") != "assistant":
            continue

        for tool_call in message.get("tool_calls", []):
            function = tool_call.get("function", {})
            if not isinstance(function, dict):
                continue

            calls.append({
                "name": function.get("name"),
                "arguments": function.get("arguments", "{}")
            })

    return calls


def parse_tool_results(messages: list):
    results = []

    for message in messages:
        if message.get("role") != "tool":
            continue

        try:
            results.append(json.loads(message.get("content", "")))
        except (json.JSONDecodeError, TypeError):
            continue

    return results


def is_rate_limit(error):
    if isinstance(error, BaseExceptionGroup):
        return any(is_rate_limit(item) for item in error.exceptions)

    return getattr(error, "status_code", None) == 429


def rate_limit_retry_after(error):
    """Extract Groq's retry window from the provider error, if supplied."""
    if isinstance(error, BaseExceptionGroup):
        for item in error.exceptions:
            value = rate_limit_retry_after(item)
            if value:
                return value

    message = str(error)
    match = re.search(r"try again in\\s+([0-9hms ]+)", message, re.IGNORECASE)
    return match.group(1).strip() if match else None


@router.post("/chat")
async def chat(
    request: ChatRequest,
    current_user: dict = Depends(get_current_user),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    db = get_database()
    session_id = request.session_id or str(uuid4())

    # History stays on the server, so a client cannot forge tool results.
    key = {"session_id": session_id, "user_id": current_user["user_id"]}
    session = db["chat_sessions"].find_one(key)
    history = session["history"] if session else []

    try:
        result = await run_genie_agent(
            user_message=request.message,
            jwt_token=credentials.credentials,
            history=history,
            user_profile=current_user
        )

    except Exception as error:
        if is_rate_limit(error):
            retry_after = rate_limit_retry_after(error)
            if retry_after:
                detail = (
                    "The AI provider has reached its request limit. "
                    f"Please retry in {retry_after}. No order has been placed."
                )
            else:
                detail = (
                    "The AI provider has temporarily reached its request limit. "
                    "Please retry later. No order has been placed."
                )

            raise HTTPException(
                status_code=429,
                detail=detail
            )

        logger.exception("Chat request failed")

        raise HTTPException(
            status_code=502,
            detail="Genie could not complete the request. Please retry."
        )

    full_history = [
        m for m in result["history"] if m.get("role") != "system"
    ]

    # Messages created by this turn start at the latest user message.
    turn_start = max(
        (i for i, m in enumerate(full_history) if m.get("role") == "user"),
        default=0
    )
    turn_results = parse_tool_results(full_history[turn_start:])

    saved = trim_history(full_history)
    preview, _ = get_pending_preview(saved)

    db["chat_sessions"].update_one(
        key,
        {"$set": {
            "history": saved,
            "updated_at": datetime.now(timezone.utc)
        }},
        upsert=True
    )

    return {
        "session_id": session_id,
        "reply": result["reply"],
        "preview": preview,
        "tool_calls": parse_tool_calls(full_history[turn_start:]),
        "tool_results": turn_results,
        "usage": result.get("usage", {})
    }
