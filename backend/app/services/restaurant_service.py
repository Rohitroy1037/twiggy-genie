import re

from app.database.mongodb import get_database

from app.services.distance_service import (
    calculate_distance,
    calculate_travel_time,
    calculate_delivery_eta
)


def search_restaurants(
    city=None,
    cuisine=None,
    min_rating=None,
    is_open=None,
    veg_only=None,
    max_price=None
):
    db = get_database()

    # MongoDB query
    query = {}

    # City filter
    if city:
        query["city"] = {
            "$regex": f"^{re.escape(city.strip())}$",
            "$options": "i"
        }

    # Cuisine filter
    if cuisine:
        query["cuisine"] = {
            "$regex": re.escape(cuisine.strip()),
            "$options": "i"
        }

    # Minimum rating filter
    if min_rating is not None:
        query["rating"] = {"$gte": min_rating}

    # Restaurant availability filter
    if is_open is not None:
        query["is_open"] = is_open

    # Vegetarian / price filters use the dishes collection:
    # keep restaurants that have at least one matching dish.
    dish_query = {}

    if veg_only:
        dish_query["veg_type"] = "veg"

    if max_price is not None:
        dish_query["price"] = {"$lte": max_price}

    if dish_query:
        query["id"] = {
            "$in": db["dishes"].distinct("restaurant_id", dish_query)
        }

    # Fetch restaurants from MongoDB
    restaurants = list(
        db["restaurants"].find(
            query,
            {"_id": 0}
        ).sort("rating", -1)
    )

    return restaurants

def add_delivery_estimates(restaurants: list, user_profile: dict):
    db = get_database()

    customer_lat = user_profile.get("latitude")
    customer_lng = user_profile.get("longitude")

    for restaurant in restaurants:

        if customer_lat is None or customer_lng is None:
            restaurant["distance_km"] = None
            restaurant["travel_time_minutes"] = None
            restaurant["preparation_time_minutes"] = None
            restaurant["estimated_delivery_minutes"] = None
            continue

        distance = calculate_distance(
            restaurant["lat"],
            restaurant["lng"],
            customer_lat,
            customer_lng
        )

        travel_time = calculate_travel_time(distance)

        dishes = list(
            db["dishes"].find(
                {"restaurant_id": restaurant["id"]},
                {"_id": 0, "prep_minutes": 1}
            )
        )

        if dishes:
            preparation_time = round(
                sum(dish["prep_minutes"] for dish in dishes) / len(dishes)
            )
        else:
            preparation_time = 0

        eta = calculate_delivery_eta(
            preparation_time,
            travel_time
        )

        restaurant["distance_km"] = distance
        restaurant["travel_time_minutes"] = travel_time
        restaurant["preparation_time_minutes"] = preparation_time
        restaurant["estimated_delivery_minutes"] = eta

    return restaurants