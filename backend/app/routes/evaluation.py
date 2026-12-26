
from fastapi import APIRouter, HTTPException
from datetime import datetime, timezone
from uuid import uuid4

from app.database.mongodb import get_database
from app.schemas.user import UserProfile, TokenResponse
from app.utils.auth import create_access_token
from app.utils.geo import resolve_coordinates

router = APIRouter()


@router.post("/token", response_model=TokenResponse)
def create_evaluation_token(profile: UserProfile):

    try:
        db = get_database()

        user_id = str(uuid4())

        latitude, longitude = resolve_coordinates(
            profile.city,
            profile.latitude,
            profile.longitude
        )

        user_data = {
            "user_id": user_id,
            "diet": profile.diet,
            "allergens": [
                allergen.strip().lower()
                for allergen in profile.allergens
            ],
            "city": profile.city.strip(),
            "budget": profile.budget,
            "latitude": latitude,
            "longitude": longitude,
            "created_at": datetime.now(timezone.utc)
        }

        db["users"].insert_one(user_data)

        token = create_access_token(user_id)

        return {
            "token": token,
            "access_token": token,
            "token_type": "bearer",
            "user_id": user_id,
            "profile": profile
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Could not create evaluation token: {str(e)}"
        )
