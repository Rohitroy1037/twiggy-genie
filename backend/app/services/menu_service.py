
from app.database.mongodb import get_database
from app.services.guardrail_service import filter_dishes_by_profile


def get_restaurant_menu(
    restaurant_id: str,
    user_profile: dict,
    veg_type=None,
    jain_friendly=None,
    max_price=None
):
    db = get_database()

    restaurant = db["restaurants"].find_one(
        {"id": restaurant_id},
        {"_id": 0}
    )

    if not restaurant:
        return None

    query = {
        "restaurant_id": restaurant_id
    }

    # Normalize dietary input
    if veg_type:
        veg_type = (
            veg_type.strip()
            .lower()
            .replace("-", "")
            .replace("_", "")
            .replace(" ", "")
        )

        dietary_mapping = {
            "vegetarian": "veg",
            "veg": "veg",
            "nonvegetarian": "nonveg",
            "nonveg": "nonveg",
            "egg": "egg",
            "eggetarian": "egg"
        }

        normalized_veg_type = dietary_mapping.get(veg_type)

        if normalized_veg_type:
            query["veg_type"] = normalized_veg_type
        else:
            return {
                "restaurant": restaurant,
                "total_dishes": 0,
                "dishes": []
            }

    if jain_friendly is not None:
        query["jain_friendly"] = jain_friendly

    if max_price is not None:
        query["price"] = {
            "$lte": max_price
        }

    dishes = list(
        db["dishes"].find(
            query,
            {"_id": 0}
        ).sort("rating", -1)
    )

    # Apply user's saved dietary and allergen restrictions
    dishes = filter_dishes_by_profile(
        dishes,
        user_profile
    )

    return {
        "restaurant": restaurant,
        "total_dishes": len(dishes),
        "dishes": dishes
    }
