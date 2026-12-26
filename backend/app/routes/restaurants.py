
from fastapi import APIRouter, Depends, Query, HTTPException

from app.services.restaurant_service import (
    search_restaurants,
    add_delivery_estimates
)
from app.services.menu_service import get_restaurant_menu
from app.utils.dependencies import get_current_user

router = APIRouter()


# Search restaurants
@router.get("")
def get_restaurants(
    city: str = None,
    cuisine: str = None,
    min_rating: float = Query(default=None, ge=0, le=5),
    is_open: bool = None,
    veg_only: bool = None,
    max_price: float = Query(default=None, gt=0),
    current_user: dict = Depends(get_current_user)
):
    search_city = city if city else current_user["city"]

    # Fetch restaurants using search filters
    restaurants = search_restaurants(
        city=search_city,
        cuisine=cuisine,
        min_rating=min_rating,
        is_open=is_open,
        veg_only=veg_only,
        max_price=max_price
    )

    # Calculate distance and delivery ETA
    restaurants = add_delivery_estimates(
        restaurants,
        current_user
    )

    return {
        "message": "Restaurants fetched successfully",
        "total": len(restaurants),
        "restaurants": restaurants
    }


# Get restaurant menu
@router.get("/{restaurant_id}/menu")
def get_menu(
    restaurant_id: str,
    veg_type: str = None,
    jain_friendly: bool = None,
    max_price: float = Query(default=None, gt=0),
    current_user: dict = Depends(get_current_user)
):
    menu_data = get_restaurant_menu(
        restaurant_id=restaurant_id,
        user_profile=current_user,
        veg_type=veg_type,
        jain_friendly=jain_friendly,
        max_price=max_price
    )

    if menu_data is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    return {
        "message": "Restaurant menu fetched successfully",
        **menu_data
    }
