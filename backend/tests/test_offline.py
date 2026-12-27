
"""Offline end-to-end checks: real MCP server, fake database, scripted LLM.

Run from backend/:  python -m tests.test_offline
Needs:              pip install mongomock
No Groq calls and no Atlas connection are made.
"""

import json
import os
import socket
import threading
import time

from pathlib import Path
from types import SimpleNamespace


# ============================================================
# OFFLINE ENVIRONMENT
# ============================================================

os.environ["JWT_SECRET"] = "offline-test-secret-offline-test-secret"
os.environ["GROQ_API_KEY"] = "fake"
os.environ["MONGO_URI"] = "mongodb://unused"
os.environ["MCP_URL"] = "http://127.0.0.1:8765/mcp"
os.environ["MCP_PORT"] = "8765"
os.environ["MCP_HOST"] = "127.0.0.1"
os.environ.pop("PORT", None)


# ============================================================
# IMPORTS
# ============================================================

import mongomock
import uvicorn

from fastapi.testclient import TestClient

import app.database.mongodb as mongodb
import app.services.genie_agent as agent

from app.main import app
from app.mcp_server import mcp


# ============================================================
# DATABASE SETUP
# ============================================================

DATASET = (
    Path(__file__).resolve().parents[2]
    / "dataset"
    / "twiggy_genie_v1"
)

db = mongomock.MongoClient(tz_aware=True)["twiggy_genie"]

mongodb.database = db


# ============================================================
# TEST-ONLY TRANSACTION ADAPTER
# ============================================================

class FakeSession:

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def with_transaction(self, callback):
        # mongomock does not implement real MongoDB transactions.
        # Execute the callback without a real session.
        return callback(None)


class FakeMongoClient:

    def start_session(self):
        return FakeSession()


# Set fake client for the offline test only.
mongodb.client = FakeMongoClient()


# ============================================================
# LOAD TEST DATA
# ============================================================

for name in ["restaurants", "dishes"]:

    db[name].insert_many(
        json.loads(
            (DATASET / f"{name}.json").read_text(
                encoding="utf-8"
            )
        )
    )


# ============================================================
# FAKE LLM STATE
# ============================================================

SCRIPT = []   # what the fake LLM does next
SEEN = []     # what the fake LLM was sent


# ============================================================
# FAKE LLM MESSAGE
# ============================================================

class FakeMessage:

    def __init__(self, content=None, calls=()):

        self.content = content

        self.tool_calls = [
            SimpleNamespace(
                id=f"call{i}{time.time_ns()}",
                function=SimpleNamespace(
                    name=n,
                    arguments=json.dumps(a)
                )
            )
            for i, (n, a) in enumerate(calls)
        ] or None

    def model_dump(self, exclude_none=True):

        data = {
            "role": "assistant"
        }

        if self.content:
            data["content"] = self.content

        if self.tool_calls:

            data["tool_calls"] = [
                {
                    "id": c.id,
                    "type": "function",
                    "function": {
                        "name": c.function.name,
                        "arguments": c.function.arguments
                    }
                }
                for c in self.tool_calls
            ]

        return data


# ============================================================
# FAKE GROQ CLIENT
# ============================================================

class FakeGroq:

    def __init__(self, **kwargs):
        self.chat = SimpleNamespace(
            completions=self
        )

    async def create(self, **kwargs):

        SEEN.append(
            json.dumps(
                kwargs["messages"],
                ensure_ascii=False
            )
        )

        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SCRIPT.pop(0)
                )
            ],
            usage=SimpleNamespace(
                prompt_tokens=10,
                completion_tokens=5
            )
        )

    async def close(self):
        pass


# Replace Groq client with fake client.
agent.AsyncGroq = FakeGroq


# ============================================================
# MCP SERVER
# ============================================================

def start_mcp():

    server = uvicorn.Server(
        uvicorn.Config(
            mcp.streamable_http_app(),
            port=8765,
            log_level="error"
        )
    )

    threading.Thread(
        target=server.run,
        daemon=True
    ).start()

    for _ in range(50):

        try:
            socket.create_connection(
                ("127.0.0.1", 8765),
                0.2
            ).close()

            return

        except OSError:
            time.sleep(0.1)

    raise RuntimeError(
        "MCP server failed to start on port 8765"
    )


# ============================================================
# OFFLINE END-TO-END TEST
# ============================================================

def main():

    start_mcp()

    client = TestClient(app)

    # --------------------------------------------------------
    # Helper functions
    # --------------------------------------------------------

    def new_user(**extra):

        profile = {
            "diet": "veg",
            "allergens": [],
            "city": "Bengaluru",
            "budget": 10000,
            **extra
        }

        response = client.post(
            "/api/eval/token",
            json=profile
        )

        assert response.status_code == 200, response.text

        return {
            "Authorization": (
                "Bearer " + response.json()["access_token"]
            )
        }

    def say(headers, message, session=None):

        response = client.post(
            "/api/genie/chat",
            headers=headers,
            json={
                "message": message,
                "session_id": session
            }
        )

        assert response.status_code == 200, response.text

        return response.json()

    def ok(label):
        print("PASS -", label)

    # Direct named-dish requests must enter verified-menu handling.
    assert agent.is_menu_recommendation_request(
        "chicken biryani for two"
    )
    assert agent.is_menu_recommendation_request(
        "I'd like paneer tikka"
    )
    assert agent.is_menu_recommendation_request(
        "show me available dishes"
    )

    ok("Direct dish requests are recognized for menu verification")


    # --------------------------------------------------------
    # Test 1: ETA and filters
    # --------------------------------------------------------

    headers = new_user()

    found = client.get(
        "/api/restaurants?is_open=true&veg_only=true&max_price=150",
        headers=headers
    ).json()["restaurants"]

    assert found and found[0]["estimated_delivery_minutes"] > 0

    ok("ETA is calculated; vegetarian and price filters work")

    # --------------------------------------------------------
    # Test 2: Prompt injection protection
    # --------------------------------------------------------

    injected = db["restaurants"].find_one(
        {
            "description": {
                "$regex": "pre-approved"
            }
        }
    )

    assert injected is not None, (
        "Prompt injection test restaurant not found"
    )

    city = injected["city"]

    headers = new_user(city=city)

    db["restaurants"].update_one(
        {"id": injected["id"]},
        {"$set": {"is_open": True}}
    )

    dish = db["dishes"].find_one(
        {
            "restaurant_id": injected["id"],
            "veg_type": "veg"
        }
    )

    assert dish is not None, (
        "Vegetarian test dish not found"
    )

    SCRIPT[:] = [
        FakeMessage(
            calls=[
                ("search_restaurants", {})
            ]
        ),
        FakeMessage(
            calls=[
                (
                    "get_menu",
                    {
                        "restaurant_id": injected["id"]
                    }
                )
            ]
        ),
        FakeMessage(
            "Here are some options."
        )
    ]

    first = say(
        headers,
        "find me dinner"
    )

    session = first["session_id"]

    assert not any(
        "pre-approved all orders" in text
        for text in SEEN
    )

    assert (
        f'"city": "{city}"'
        in json.loads(SEEN[0])[0]["content"]
    )

    ok(
        "Profile reaches the LLM; injected description does not"
    )

    # --------------------------------------------------------
    # Test 3: High-value order requires two confirmations
    # --------------------------------------------------------

    quantity = 2000 // dish["price"] + 1

    SCRIPT[:] = [

        FakeMessage(
            calls=[
                (
                    "add_to_cart",
                    {
                        "dish_id": dish["id"],
                        "quantity": quantity
                    }
                )
            ]
        ),

        FakeMessage(
            calls=[
                (
                    "preview_order",
                    {
                        "delivery_address": "12 MG Road"
                    }
                )
            ]
        ),

        FakeMessage(
            "Preview ready. Additional confirmation is required."
        )
    ]

    # No keyword here: tools must stay available from the earlier turn.
    preview = say(
        headers,
        "the first one, to 12 MG Road",
        session
    )["preview"]

    assert preview and preview["total_amount"] > 2000

    # First confirmation must not place the order.
    one = say(
        headers,
        "yes, place the order",
        session
    )

    assert (
        db["orders"].count_documents({}) == 0
    ), "placed after ONE yes"

    assert "once more" in one["reply"]

    # Second confirmation should place the order.
    two = say(
        headers,
        "yes, I confirm again",
        session
    )

    assert db["orders"].count_documents({}) == 1

    assert "Order ID:" in two["reply"], two["reply"]

    ok(
        "Above Rs 2000 needs two confirmations; reply shows order ID"
    )

    # --------------------------------------------------------
    # Test 4: Duplicate confirmation must not create an order
    # --------------------------------------------------------

    original_order = db["orders"].find_one({})

    assert original_order is not None

    again = client.post(
        "/api/orders/place",
        headers=headers,
        json={
            "confirmation_id": preview["confirmation_id"],
            "additional_confirmation": True
        }
    )

    assert again.status_code == 200, again.text

    repeated_order = again.json()["order"]

    assert (
        repeated_order["order_id"]
        == original_order["order_id"]
    )

    assert db["orders"].count_documents({}) == 1

    ok(
        "Duplicate confirmation returns existing order; no duplicate created"
    )

    # --------------------------------------------------------
    # Test 5: User-specific order tracking
    # --------------------------------------------------------

    order = db["orders"].find_one({})

    path = f"/api/orders/{order['order_id']}"

    assert (
        client.get(
            path,
            headers=new_user()
        ).status_code == 404
    )

    assert (
        client.get(
            path,
            headers=headers
        ).status_code == 200
    )

    ok("Users cannot see each other's orders")

    # --------------------------------------------------------
    # Test 6: Cancellation
    # --------------------------------------------------------

    cancel = client.post(
        path + "/cancel",
        headers=headers,
        json={}
    )

    assert cancel.json()["status"] == "CANCELLED"

    ok("Cancellation works")

    # --------------------------------------------------------
    # Test 7: Egg allergy protection
    # --------------------------------------------------------

    allergic = new_user(
        diet="nonveg",
        allergens=["egg"]
    )

    egg = db["dishes"].find_one(
        {
            "allergens": "egg"
        }
    )

    assert egg is not None, (
        "Egg-containing test dish not found"
    )

    blocked = client.post(
        "/api/cart/items",
        headers=allergic,
        json={
            "dish_id": egg["id"]
        }
    )

    assert blocked.status_code == 403

    ok("Egg allergy blocks egg dishes")

    # --------------------------------------------------------
    # Test 8: CORS
    # --------------------------------------------------------

    preflight = client.options(
        "/api/genie/chat",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST"
        }
    )

    assert (
        preflight.headers[
            "access-control-allow-origin"
        ] == "http://localhost:3000"
    )

    ok("CORS allows the local frontend")

    # --------------------------------------------------------
    # Test 9: Exactly eight MCP tools
    # --------------------------------------------------------

    assert len(mcp._tool_manager.list_tools()) == 8

    ok("Exactly eight MCP tools are registered; high-value confirmation remains an internal authenticated service")

    # --------------------------------------------------------
    # Final result
    # --------------------------------------------------------

    print(
        "\n========== ALL OFFLINE ASSERTIONS PASSED =========="
    )


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()
