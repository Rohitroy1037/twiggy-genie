"""Authentication route tests using an isolated in-memory MongoDB."""

import mongomock
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.routes import auth


def build_client(monkeypatch):
    db = mongomock.MongoClient(tz_aware=True)["twiggy_auth_test"]
    monkeypatch.setattr(auth, "get_database", lambda: db)
    monkeypatch.setattr(auth, "create_access_token", lambda user_id: "unit-test-token")
    monkeypatch.setattr(
        auth,
        "resolve_coordinates",
        lambda city, latitude=None, longitude=None: (28.6139, 77.2090)
    )

    app = FastAPI()
    app.include_router(auth.router, prefix="/api/auth")
    return TestClient(app), db


def test_signup_login_duplicate_and_password_safety(monkeypatch):
    client, db = build_client(monkeypatch)
    payload = {
        "email": "  rohit@example.test ",
        "password": "unit-test-password",
        "diet": "veg",
        "allergens": ["Peanut", " peanut ", "Dairy"],
        "city": "Delhi",
        "budget": 800
    }

    signup = client.post("/api/auth/signup", json=payload)
    assert signup.status_code == 201, signup.text

    body = signup.json()
    assert body["token"] == body["access_token"] == "unit-test-token"
    assert body["token_type"] == "bearer"
    assert body["profile"]["allergens"] == ["dairy", "peanut"]
    assert "password" not in body
    assert "password_hash" not in body

    stored = db["users"].find_one({"email": "rohit@example.test"})
    assert stored is not None
    assert stored["password_hash"] != payload["password"]

    duplicate = client.post("/api/auth/signup", json=payload)
    assert duplicate.status_code == 409

    login = client.post(
        "/api/auth/login",
        json={"email": "ROHIT@example.test", "password": "unit-test-password"}
    )
    assert login.status_code == 200, login.text
    assert login.json()["user_id"] == body["user_id"]

    wrong_password = client.post(
        "/api/auth/login",
        json={"email": "rohit@example.test", "password": "incorrect-test-password"}
    )
    assert wrong_password.status_code == 401

    unknown_user = client.post(
        "/api/auth/login",
        json={"email": "unknown@example.test", "password": "incorrect-test-password"}
    )
    assert unknown_user.status_code == 401


def test_signup_rejects_invalid_email_and_short_password(monkeypatch):
    client, _ = build_client(monkeypatch)
    base = {
        "diet": "veg",
        "allergens": [],
        "city": "Delhi",
        "budget": 500
    }

    invalid_email = client.post(
        "/api/auth/signup",
        json={**base, "email": "not-an-email", "password": "unit-test-password"}
    )
    assert invalid_email.status_code == 422

    short_password = client.post(
        "/api/auth/signup",
        json={**base, "email": "valid@example.test", "password": "short"}
    )
    assert short_password.status_code == 422
