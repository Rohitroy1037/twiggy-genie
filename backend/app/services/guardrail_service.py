
ALLERGEN_ALIASES = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "tree_nut": "tree_nut",
    "tree_nuts": "tree_nut",
}


def normalize_allergen(allergen: str) -> str:
    """
    Converts allergen names into a standard format.
    Example: peanuts -> peanut
    """

    if not isinstance(allergen, str):
        return ""

    allergen = allergen.strip().lower()

    return ALLERGEN_ALIASES.get(allergen, allergen)


def is_dish_allowed(dish: dict, user_profile: dict) -> bool:
    """
    Checks whether a dish satisfies the user's saved
    dietary preferences and allergen restrictions.

    Missing allergen information is treated as unsafe
    when the user has saved allergies.
    """

    if not isinstance(dish, dict):
        return False

    if not isinstance(user_profile, dict):
        user_profile = {}

    # --------------------------------------------------
    # 1. DIETARY RESTRICTIONS
    # --------------------------------------------------

    diet = (
        user_profile.get("diet") or "nonveg"
    ).strip().lower()

    dish_type = (
        dish.get("veg_type") or ""
    ).strip().lower()

    if diet in ["veg", "vegetarian"]:
        if dish_type != "veg":
            return False

    elif diet == "jain":
        if dish_type != "veg":
            return False

        if dish.get("jain_friendly") is not True:
            return False

    elif diet == "eggetarian":
        if dish_type not in ["veg", "egg"]:
            return False

    elif diet in ["nonveg", "non-veg", "non vegetarian"]:
        if dish_type not in ["veg", "egg", "nonveg"]:
            return False

    # --------------------------------------------------
    # 2. NORMALIZE USER ALLERGIES
    # --------------------------------------------------

    user_allergens = user_profile.get("allergens") or []

    if not isinstance(user_allergens, list):
        return False

    normalized_user_allergens = {
        normalize_allergen(allergen)
        for allergen in user_allergens
        if isinstance(allergen, str) and allergen.strip()
    }

    # No saved allergies: no allergen-based filtering.
    if not normalized_user_allergens:
        return True

    # --------------------------------------------------
    # 3. CHECK DISH ALLERGEN INFORMATION
    # --------------------------------------------------

    raw_dish_allergens = dish.get("allergens")

    # Missing, null, empty, or invalid allergen data:
    # reject the dish when user has saved allergies.
    if not isinstance(raw_dish_allergens, list):
        return False

    if not raw_dish_allergens:
        return False

    # Reject malformed allergen entries.
    if not all(
        isinstance(allergen, str) and allergen.strip()
        for allergen in raw_dish_allergens
    ):
        return False

    dish_allergens = {
        normalize_allergen(allergen)
        for allergen in raw_dish_allergens
    }

    # --------------------------------------------------
    # 4. CHECK ALLERGEN CONFLICT
    # --------------------------------------------------

    if normalized_user_allergens.intersection(dish_allergens):
        return False

    return True


def filter_dishes_by_profile(
    dishes: list,
    user_profile: dict
) -> list:
    """
    Returns only dishes that satisfy the user's
    saved dietary and allergen restrictions.
    """

    if not isinstance(dishes, list):
        return []

    allowed_dishes = []

    for dish in dishes:
        if is_dish_allowed(dish, user_profile):
            allowed_dishes.append(dish)

    return allowed_dishes
