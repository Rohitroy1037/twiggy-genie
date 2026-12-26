from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status
from pymongo.errors import DuplicateKeyError
from pwdlib import PasswordHash

from app.database.mongodb import get_database
from app.schemas.user import LoginRequest, SignupRequest, UserProfile
from app.utils.auth import create_access_token
from app.utils.geo import resolve_coordinates


router = APIRouter()
password_hash = PasswordHash.recommended()


def _auth_response(user: dict):
    profile = UserProfile(
        diet=user["diet"],
        allergens=user.get("allergens", []),
        city=user["city"],
        budget=user.get("budget", 500),
        latitude=user.get("latitude"),
        longitude=user.get("longitude")
    )
    token = create_access_token(user["user_id"])
    return {
        "token": token,
        "access_token": token,
        "token_type": "bearer",
        "user_id": user["user_id"],
        "profile": profile.model_dump()
    }


@router.post("/signup", status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest):
    db = get_database()
    db["users"].create_index("email", unique=True, sparse=True)

    latitude, longitude = resolve_coordinates(payload.city, None, None)
    user = {
        "user_id": str(uuid4()),
        "email": payload.email,
        "password_hash": password_hash.hash(payload.password),
        "diet": payload.diet,
        "allergens": sorted({
            item.strip().lower()
            for item in payload.allergens
            if item and item.strip()
        }),
        "city": payload.city.strip(),
        "budget": payload.budget,
        "latitude": latitude,
        "longitude": longitude,
        "created_at": datetime.now(timezone.utc)
    }

    try:
        db["users"].insert_one(user)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists"
        )

    return {
        "message": "Account created successfully",
        **_auth_response(user)
    }


@router.post("/login")
def login(payload: LoginRequest):
    db = get_database()
    email = payload.email.strip().lower()
    user = db["users"].find_one({"email": email})

    # Keep the response identical for unknown users and wrong passwords.
    if (
        not user
        or not user.get("password_hash")
        or not password_hash.verify(payload.password, user["password_hash"])
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    return {
        "message": "Login successful",
        **_auth_response(user)
    }
