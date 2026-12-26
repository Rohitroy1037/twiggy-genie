
from datetime import datetime, timezone, timedelta

from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError

from app.database.mongodb import get_database
from app.services.guardrail_service import is_dish_allowed


def calculate_cart_total(items):
    return sum(item["price"] * item["quantity"] for item in items)


def get_authoritative_cart_items(items, db):
    authoritative_items = []

    for item in items:
        dish = db["dishes"].find_one(
            {"id": item["dish_id"]},
            {"_id": 0}
        )

        if not dish:
            raise HTTPException(
                status_code=404,
                detail=f"Dish {item['dish_id']} not found"
            )

        updated_item = item.copy()
        updated_item["name"] = dish["name"]
        updated_item["price"] = dish["price"]
        updated_item["restaurant_id"] = dish["restaurant_id"]

        authoritative_items.append(updated_item)

    return authoritative_items


def validate_cart_budget(items, user, db):
    budget = user.get("budget")

    if budget is None:
        return

    authoritative_items = get_authoritative_cart_items(items, db)
    cart_total = calculate_cart_total(authoritative_items)

    if cart_total > budget:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Cart total Rs. {cart_total:.2f} exceeds "
                f"your budget of Rs. {budget:.2f}"
            )
        )


def get_cart_version(cart):
    return cart.get("cart_version", 0)


def reject_if_checkout_locked(cart):
    if cart and cart.get("checkout_in_progress") is True:
        raise HTTPException(
            status_code=409,
            detail="Checkout is in progress. Cart cannot be modified."
        )


def recover_stale_checkout_lock(user_id, db, stale_after_seconds=600):
    """
    Recover a checkout lock older than the configured threshold.

    If an order already exists for this cart version:
        Clear the cart and release the lock.

    If no order exists:
        Release the lock and preserve cart items.
    """

    now = datetime.now(timezone.utc)
    stale_before = now - timedelta(seconds=stale_after_seconds)

    cart = db["carts"].find_one({
        "user_id": user_id,
        "checkout_in_progress": True,
        "checkout_started_at": {"$lte": stale_before}
    })

    if not cart:
        return False

    checkout_id = cart.get("checkout_id")
    cart_version = get_cart_version(cart)

    if not checkout_id:
        return False

    existing_order = db["orders"].find_one({
        "user_id": user_id,
        "cart_version": cart_version
    })

    lock_filter = {
        "user_id": user_id,
        "cart_version": cart_version,
        "checkout_in_progress": True,
        "checkout_id": checkout_id,
        "checkout_started_at": {"$lte": stale_before}
    }

    if existing_order:
        result = db["carts"].update_one(
            lock_filter,
            {
                "$set": {
                    "items": [],
                    "checkout_in_progress": False,
                    "updated_at": now
                },
                "$unset": {
                    "checkout_id": "",
                    "checkout_started_at": ""
                },
                "$inc": {
                    "cart_version": 1
                }
            }
        )
    else:
        result = db["carts"].update_one(
            lock_filter,
            {
                "$set": {
                    "checkout_in_progress": False,
                    "updated_at": now
                },
                "$unset": {
                    "checkout_id": "",
                    "checkout_started_at": ""
                }
            }
        )

    return result.modified_count == 1


def get_or_create_cart(user_id, db):
    cart = db["carts"].find_one({"user_id": user_id})

    if cart:
        return cart

    now = datetime.now(timezone.utc)

    new_cart = {
        "user_id": user_id,
        "items": [],
        "cart_version": 0,
        "checkout_in_progress": False,
        "created_at": now,
        "updated_at": now
    }

    try:
        db["carts"].insert_one(new_cart)
    except DuplicateKeyError:
        pass

    return db["carts"].find_one({"user_id": user_id})


def add_item_to_cart(user: dict, dish_id: str, quantity: int):
    db = get_database()

    if quantity < 1 or quantity > 20:
        raise HTTPException(
            status_code=400,
            detail="Quantity must be between 1 and 20"
        )

    dish = db["dishes"].find_one(
        {"id": dish_id},
        {"_id": 0}
    )

    if not dish:
        raise HTTPException(status_code=404, detail="Dish not found")

    if not is_dish_allowed(dish, user):
        raise HTTPException(
            status_code=403,
            detail="This dish does not match your diet or allergen restrictions"
        )

    user_id = user["user_id"]

    # Recover stale lock before checking cart availability.
    get_or_create_cart(user_id, db)

    recover_stale_checkout_lock(user_id, db)

    cart = db["carts"].find_one({"user_id": user_id})

    if not cart:
        raise HTTPException(
            status_code=404,
            detail="Cart not found"
        )

    reject_if_checkout_locked(cart)

    items = cart.get("items", [])
    version = get_cart_version(cart)

    existing_item = next(
        (item for item in items if item["dish_id"] == dish_id),
        None
    )

    proposed_items = [item.copy() for item in items]

    if existing_item:
        new_quantity = existing_item["quantity"] + quantity

        if new_quantity > 20:
            raise HTTPException(
                status_code=400,
                detail="Maximum quantity for a dish is 20"
            )

        for item in proposed_items:
            if item["dish_id"] == dish_id:
                item["quantity"] = new_quantity
                break

    else:
        if items and items[0]["restaurant_id"] != dish["restaurant_id"]:
            raise HTTPException(
                status_code=400,
                detail="You can add dishes from only one restaurant at a time"
            )

        cart_item = {
            "dish_id": dish["id"],
            "restaurant_id": dish["restaurant_id"],
            "name": dish["name"],
            "quantity": quantity,
            "price": dish["price"]
        }

        proposed_items.append(cart_item)

    validate_cart_budget(proposed_items, user, db)

    now = datetime.now(timezone.utc)

    # Atomic update: lock and cart version must still match.
    query = {
        "user_id": user_id,
        "checkout_in_progress": {"$ne": True},
        "cart_version": version
    }

    if existing_item:
        result = db["carts"].update_one(
            {
                **query,
                "items.dish_id": dish_id
            },
            {
                "$inc": {
                    "items.$.quantity": quantity,
                    "cart_version": 1
                },
                "$set": {
                    "items.$.price": dish["price"],
                    "items.$.name": dish["name"],
                    "updated_at": now
                }
            }
        )

    else:
        result = db["carts"].update_one(
            query,
            {
                "$push": {"items": cart_item},
                "$inc": {"cart_version": 1},
                "$set": {"updated_at": now}
            }
        )

    if result.modified_count != 1:
        raise HTTPException(
            status_code=409,
            detail="Cart changed or checkout started. Please retry."
        )

    return get_user_cart(user)


def get_user_cart(user: dict):
    db = get_database()

    cart = db["carts"].find_one(
        {"user_id": user["user_id"]},
        {"_id": 0}
    )

    if not cart:
        return {
            "user_id": user["user_id"],
            "items": [],
            "total_items": 0,
            "total_amount": 0,
            "cart_version": 0
        }

    items = get_authoritative_cart_items(
        cart.get("items", []),
        db
    )

    total_items = 0
    total_amount = 0

    for item in items:
        item["subtotal"] = item["price"] * item["quantity"]
        total_items += item["quantity"]
        total_amount += item["subtotal"]

    return {
        "user_id": user["user_id"],
        "items": items,
        "total_items": total_items,
        "total_amount": total_amount,
        "cart_version": get_cart_version(cart)
    }


def update_cart_item(user: dict, dish_id: str, quantity: int):
    db = get_database()

    if quantity < 1 or quantity > 20:
        raise HTTPException(
            status_code=400,
            detail="Quantity must be between 1 and 20"
        )

    user_id = user["user_id"]

    # Recover stale lock before checking cart availability.
    recover_stale_checkout_lock(user_id, db)

    cart = db["carts"].find_one({"user_id": user_id})

    if not cart:
        raise HTTPException(status_code=404, detail="Cart not found")

    reject_if_checkout_locked(cart)

    version = get_cart_version(cart)
    proposed_items = [item.copy() for item in cart.get("items", [])]

    item_exists = False

    for item in proposed_items:
        if item["dish_id"] == dish_id:
            item_exists = True
            item["quantity"] = quantity
            break

    if not item_exists:
        raise HTTPException(
            status_code=404,
            detail="Item not found in cart"
        )

    validate_cart_budget(proposed_items, user, db)

    result = db["carts"].update_one(
        {
            "user_id": user_id,
            "checkout_in_progress": {"$ne": True},
            "cart_version": version,
            "items.dish_id": dish_id
        },
        {
            "$set": {
                "items.$.quantity": quantity,
                "updated_at": datetime.now(timezone.utc)
            },
            "$inc": {"cart_version": 1}
        }
    )

    if result.modified_count != 1:
        raise HTTPException(
            status_code=409,
            detail="Cart changed or checkout started. Please retry."
        )

    return get_user_cart(user)


def remove_cart_item(user: dict, dish_id: str):
    db = get_database()
    user_id = user["user_id"]

    # Recover stale lock before checking cart availability.
    recover_stale_checkout_lock(user_id, db)

    cart = db["carts"].find_one({"user_id": user_id})

    if not cart:
        raise HTTPException(status_code=404, detail="Cart not found")

    reject_if_checkout_locked(cart)

    version = get_cart_version(cart)

    item_exists = any(
        item["dish_id"] == dish_id
        for item in cart.get("items", [])
    )

    if not item_exists:
        raise HTTPException(
            status_code=404,
            detail="Item not found in cart"
        )

    result = db["carts"].update_one(
        {
            "user_id": user_id,
            "checkout_in_progress": {"$ne": True},
            "cart_version": version,
            "items.dish_id": dish_id
        },
        {
            "$pull": {
                "items": {"dish_id": dish_id}
            },
            "$inc": {"cart_version": 1},
            "$set": {
                "updated_at": datetime.now(timezone.utc)
            }
        }
    )

    if result.modified_count != 1:
        raise HTTPException(
            status_code=409,
            detail="Cart changed or checkout started. Please retry."
        )

    return get_user_cart(user)
