from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timezone

from app.utils.dependencies import get_current_user
from app.database.mongodb import get_database
from app.schemas.user import ProfileUpdate
from app.utils.geo import resolve_coordinates

router = APIRouter()


# Get current user profile
@router.get("/me")
def get_my_profile(current_user: dict = Depends(get_current_user)):
    return {
        "message": "Profile fetched successfully",
        "profile": current_user
    }


# Update current user profile
@router.put("/me")
def update_my_profile(
    profile_data: ProfileUpdate,
    current_user: dict = Depends(get_current_user)
):
    db = get_database()

    update_data = profile_data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="Please provide at least one field to update"
        )

    if "allergens" in update_data:
        update_data["allergens"] = [
            allergen.strip().lower()
            for allergen in update_data["allergens"]
        ]

    if "city" in update_data:
        update_data["city"] = update_data["city"].strip()

        # A new city must not keep the old city's coordinates.
        update_data["latitude"], update_data["longitude"] = (
            resolve_coordinates(
                update_data["city"],
                update_data.get("latitude"),
                update_data.get("longitude")
            )
        )

    update_data["updated_at"] = datetime.now(timezone.utc)

    result = db["users"].update_one(
        {"user_id": current_user["user_id"]},
        {"$set": update_data}
    )

    if result.matched_count == 0:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    updated_user = db["users"].find_one(
        {"user_id": current_user["user_id"]},
        {"_id": 0}
    )

    return {
        "message": "Profile updated successfully",
        "profile": updated_user
    }