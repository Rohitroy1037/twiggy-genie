import time

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError

from app.database.mongodb import get_database
from app.services.guardrail_service import is_dish_allowed

from app.services.distance_service import (
    calculate_distance,
    calculate_travel_time,
    calculate_delivery_eta
)

from app.services.cart_service import recover_stale_checkout_lock
from app.database import mongodb


def _as_utc_datetime(value):
    """Normalize MongoDB datetimes (aware or naive) to aware UTC."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def validate_order_budget(total_amount: float, user: dict):
    budget = user.get("budget")

    if budget is None:
        return

    if total_amount > budget:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Order total Rs. {total_amount:.2f} exceeds "
                f"your budget of Rs. {budget:.2f}"
            )
        )


def ensure_order_indexes(db):
    """
    Existing orders without cart_version are excluded.
    New orders get one unique record per user/cart version.
    """
    db["orders"].create_index(
        [
            ("user_id", 1),
            ("cart_version", 1)
        ],
        unique=True,
        partialFilterExpression={
            "cart_version": {"$exists": True}
        },
        name="unique_user_cart_version"
    )


def format_order_response(order):
    created_at = order["created_at"]

    if hasattr(created_at, "isoformat"):
        created_at = created_at.isoformat()

    return {
        "order_id": order["order_id"],
        "restaurant_name": order["restaurant_name"],
        "items": order["items"],
        "total_items": order["total_items"],
        "total_amount": order["total_amount"],
        "status": order["status"],
        "delivery_address": order["delivery_address"],
        "created_at": created_at
    }


def preview_order(user: dict, delivery_address: str):
    db = get_database()

    # 1. Fetch user's cart.
    cart = db["carts"].find_one(
        {"user_id": user["user_id"]},
        {"_id": 0}
    )

    if not cart or not cart.get("items"):
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty"
        )

    if cart.get("checkout_in_progress") is True:
        raise HTTPException(
            status_code=409,
            detail="Checkout is already in progress"
        )

    cart_version = cart.get("cart_version", 0)

    restaurant_id = cart["items"][0]["restaurant_id"]

    # 2. Validate restaurant.
    restaurant = db["restaurants"].find_one(
        {"id": restaurant_id},
        {"_id": 0}
    )

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    if restaurant.get("is_open") is not True:
        raise HTTPException(
            status_code=400,
            detail="Restaurant is currently closed"
        )

    # 3. Validate dishes and calculate total.
    order_items = []
    preparation_times = []
    total_amount = 0

    for item in cart["items"]:

        dish = db["dishes"].find_one(
            {"id": item["dish_id"]},
            {"_id": 0}
        )

        if not dish:
            raise HTTPException(
                status_code=404,
                detail=f"Dish {item['dish_id']} not found"
            )

        if dish["restaurant_id"] != restaurant_id:
            raise HTTPException(
                status_code=400,
                detail="Cart contains dishes from different restaurants"
            )

        if not is_dish_allowed(dish, user):
            raise HTTPException(
                status_code=403,
                detail=(
                    f"{dish['name']} does not match "
                    "your diet or allergen restrictions"
                )
            )

        quantity = item["quantity"]
        price = dish["price"]
        subtotal = price * quantity

        order_items.append({
            "dish_id": dish["id"],
            "name": dish["name"],
            "quantity": quantity,
            "price": price,
            "subtotal": subtotal
        })

        preparation_times.append(
            dish.get("prep_minutes", 0)
        )

        total_amount += subtotal

    # 4. Validate budget.
    validate_order_budget(total_amount, user)

    preparation_time = max(preparation_times, default=0)

    # 5. Calculate delivery ETA.
    customer_lat = user.get("latitude")
    customer_lng = user.get("longitude")

    restaurant_lat = restaurant.get("lat")
    restaurant_lng = restaurant.get("lng")

    distance = None
    travel_time = None
    estimated_delivery_time = None

    if (
        customer_lat is not None
        and customer_lng is not None
        and restaurant_lat is not None
        and restaurant_lng is not None
    ):
        distance = calculate_distance(
            restaurant_lat,
            restaurant_lng,
            customer_lat,
            customer_lng
        )

        travel_time = calculate_travel_time(distance)

        estimated_delivery_time = calculate_delivery_eta(
            preparation_time,
            travel_time
        )

    # 6. Generate confirmation.
    confirmation_id = str(uuid4())

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=10)

    confirmation = {
        "confirmation_id": confirmation_id,
        "user_id": user["user_id"],
        "restaurant_id": restaurant_id,
        "restaurant_name": restaurant["name"],
        "delivery_address": delivery_address.strip(),
        "items": order_items,
        "cart_version": cart_version,
        "total_items": sum(
            item["quantity"] for item in order_items
        ),
        "total_amount": total_amount,
        "distance_km": distance,
        "travel_time_minutes": travel_time,
        "preparation_time_minutes": preparation_time,
        "estimated_delivery_minutes": estimated_delivery_time,
        "requires_additional_confirmation": total_amount > 2000,
        "status": "pending",
        "created_at": now,
        "expires_at": expires_at
    }

    # 7. Ensure cart did not change during preview creation.
    current_cart = db["carts"].find_one({
        "user_id": user["user_id"],
        "cart_version": cart_version,
        "checkout_in_progress": {"$ne": True}
    })

    if not current_cart:
        raise HTTPException(
            status_code=409,
            detail="Cart changed during preview. Please preview again."
        )

    db["order_confirmations"].insert_one(confirmation)

    # 8. Return preview.
    return {
        "confirmation_id": confirmation_id,
        "restaurant_name": restaurant["name"],
        "delivery_address": delivery_address.strip(),
        "items": order_items,
        "total_items": confirmation["total_items"],
        "total_amount": total_amount,
        "distance_km": distance,
        "travel_time_minutes": travel_time,
        "preparation_time_minutes": preparation_time,
        "estimated_delivery_minutes": estimated_delivery_time,
        "requires_additional_confirmation": total_amount > 2000,
        "expires_at": expires_at.isoformat(),
        "message": (
            "Additional explicit confirmation required because "
            "the order total exceeds Rs. 2000."
            if total_amount > 2000
            else "Please review your order and confirm before placing it."
        )
    }



def confirm_high_value_order(user: dict, confirmation_id: str):
    """Issue a short-lived, user-bound second-confirmation token."""
    db = get_database()
    now = datetime.now(timezone.utc)

    preview = db["order_confirmations"].find_one({
        "confirmation_id": confirmation_id,
        "user_id": user["user_id"],
        "status": "pending",
        "expires_at": {"$gt": now}
    })

    if not preview:
        raise HTTPException(
            status_code=400,
            detail="Invalid, expired, or already used confirmation ID"
        )

    if float(preview.get("total_amount", 0)) <= 2000:
        raise HTTPException(
            status_code=400,
            detail="Second confirmation is only required for orders above Rs. 2000"
        )

    existing_token = preview.get("high_value_confirmation_token")
    existing_expiry = _as_utc_datetime(
        preview.get("high_value_confirmation_expires_at")
    )
    if (
        existing_token
        and existing_expiry
        and existing_expiry > now
        and preview.get("high_value_confirmation_status") == "pending"
    ):
        return {
            "confirmation_id": confirmation_id,
            "high_value_confirmation_token": existing_token,
            "expires_at": existing_expiry.isoformat(),
            "message": "Second confirmation is already recorded."
        }

    token = str(uuid4())
    preview_expires_at = _as_utc_datetime(preview.get("expires_at"))
    if preview_expires_at is None:
        raise HTTPException(
            status_code=400,
            detail="Order preview has no valid expiry. Please preview again."
        )

    token_expires_at = min(
        preview_expires_at,
        now + timedelta(minutes=5)
    )

    result = db["order_confirmations"].update_one(
        {
            "confirmation_id": confirmation_id,
            "user_id": user["user_id"],
            "status": "pending",
            "expires_at": {"$gt": now},
            "high_value_confirmation_token": {"$exists": False}
        },
        {
            "$set": {
                "high_value_confirmation_token": token,
                "high_value_confirmation_expires_at": token_expires_at,
                "high_value_confirmation_status": "pending"
            }
        }
    )

    if result.modified_count != 1:
        raise HTTPException(
            status_code=409,
            detail="A second confirmation is already pending. Generate a new order preview if needed."
        )

    return {
        "confirmation_id": confirmation_id,
        "high_value_confirmation_token": token,
        "expires_at": token_expires_at.isoformat(),
        "message": "Second confirmation recorded. Use this token to place the order."
    }


def place_order(
    user: dict,
    confirmation_id: str,
    high_value_confirmation_token: str | None = None,
    additional_confirmation: bool | None = None
):
    db = get_database()
    user_id = user["user_id"]
    now = datetime.now(timezone.utc)

    ensure_order_indexes(db)

    # 1. Recover an expired checkout lock.
    recover_stale_checkout_lock(
        user_id=user_id,
        db=db,
        stale_after_seconds=600
    )

    # 2. Find a valid pending confirmation.
    confirmation = db["order_confirmations"].find_one({
        "confirmation_id": confirmation_id,
        "user_id": user_id,
        "status": "pending",
        "expires_at": {"$gt": now}
    })

    if not confirmation:
        # Preserve idempotency when this confirmation already placed an order.
        previous_confirmation = db["order_confirmations"].find_one({
            "confirmation_id": confirmation_id,
            "user_id": user_id
        })

        if previous_confirmation:
            previous_version = previous_confirmation.get("cart_version")

            if previous_version is not None:
                existing_order = db["orders"].find_one({
                    "user_id": user_id,
                    "cart_version": previous_version
                })

                if existing_order:
                    return {
                        "message": "This cart has already been checked out.",
                        "order": format_order_response(existing_order)
                    }

        raise HTTPException(
            status_code=400,
            detail="Invalid, expired, or already used confirmation ID"
        )

    # 3. Validate the preview total and high-value confirmation.
    validate_order_budget(
        confirmation["total_amount"],
        user
    )

    if confirmation["total_amount"] > 2000:
        stored_token = confirmation.get("high_value_confirmation_token")
        token_expiry = _as_utc_datetime(
            confirmation.get("high_value_confirmation_expires_at")
        )
        if (
            not high_value_confirmation_token
            or stored_token != high_value_confirmation_token
            or not token_expiry
            or token_expiry <= now
            or confirmation.get("high_value_confirmation_status") != "pending"
        ):
            raise HTTPException(
                status_code=400,
                detail="A valid second confirmation token is required for orders above Rs. 2000"
            )

    expected_version = confirmation.get("cart_version")

    if expected_version is None:
        raise HTTPException(
            status_code=400,
            detail="Confirmation is missing cart version. Please preview again."
        )

    # 4. Claim the cart atomically before starting the transaction.
    checkout_id = str(uuid4())

    claimed_cart = db["carts"].find_one_and_update(
        {
            "user_id": user_id,
            "cart_version": expected_version,
            "checkout_in_progress": {"$ne": True},
            "items": {"$ne": []}
        },
        {
            "$set": {
                "checkout_in_progress": True,
                "checkout_id": checkout_id,
                "checkout_started_at": now
            }
        },
        return_document=True
    )

    # CONCURRENCY FIX:
    # If another request owns the checkout lock, wait briefly for its
    # transaction to finish. If it succeeds, return the same order.
    if not claimed_cart:

        deadline = time.monotonic() + 5

        while time.monotonic() < deadline:

            existing_order = db["orders"].find_one({
                "user_id": user_id,
                "cart_version": expected_version
            })

            if existing_order:
                return {
                    "message": "This cart has already been checked out.",
                    "order": format_order_response(existing_order)
                }

            current_cart = db["carts"].find_one({
                "user_id": user_id
            })

            if not current_cart:
                break

            if current_cart.get("cart_version") != expected_version:
                break

            if current_cart.get("checkout_in_progress") is not True:
                break

            time.sleep(0.1)

        # Final check after waiting.
        existing_order = db["orders"].find_one({
            "user_id": user_id,
            "cart_version": expected_version
        })

        if existing_order:
            return {
                "message": "This cart has already been checked out.",
                "order": format_order_response(existing_order)
            }

        raise HTTPException(
            status_code=409,
            detail=(
                "Checkout is already in progress, or the cart has changed. "
                "Please try again."
            )
        )

    try:
        # All critical checkout operations run in one MongoDB transaction.
        def transaction_operation(session):

            # Re-read the confirmation inside the transaction.
            confirmation_tx = db["order_confirmations"].find_one({
                "confirmation_id": confirmation_id,
                "user_id": user_id,
                "status": "pending",
                "expires_at": {"$gt": datetime.now(timezone.utc)}
            }, session=session)

            if not confirmation_tx:
                raise HTTPException(
                    status_code=400,
                    detail="Confirmation ID has already been used or expired"
                )

            # 5. Revalidate restaurant availability.
            restaurant = db["restaurants"].find_one(
                {"id": confirmation_tx["restaurant_id"]},
                {"_id": 0, "is_open": 1},
                session=session
            )

            if not restaurant:
                raise HTTPException(
                    status_code=404,
                    detail="Restaurant not found"
                )

            if restaurant.get("is_open") is not True:
                raise HTTPException(
                    status_code=400,
                    detail="Restaurant is currently closed. Order cannot be placed."
                )

            # 6. Verify exact cart snapshot and checkout lock ownership.
            current_cart = db["carts"].find_one(
                {
                    "user_id": user_id,
                    "cart_version": expected_version,
                    "checkout_in_progress": True,
                    "checkout_id": checkout_id
                },
                session=session
            )

            if not current_cart:
                raise HTTPException(
                    status_code=409,
                    detail="Checkout lock was lost. Please retry."
                )

            current_items = sorted(
                (
                    item["dish_id"],
                    item["quantity"]
                )
                for item in current_cart.get("items", [])
            )

            confirmed_items = sorted(
                (
                    item["dish_id"],
                    item["quantity"]
                )
                for item in confirmation_tx["items"]
            )

            if current_items != confirmed_items:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Cart has changed since preview. "
                        "Please generate a new order preview."
                    )
                )

            # 7. Revalidate dish prices and restrictions.
            current_total = 0
            current_total_items = 0

            for confirmed_item in confirmation_tx["items"]:

                dish_id = confirmed_item["dish_id"]
                preview_price = confirmed_item["price"]

                dish = db["dishes"].find_one(
                    {"id": dish_id},
                    session=session
                )

                if not dish:
                    raise HTTPException(
                        status_code=404,
                        detail=(
                            f"Dish {dish_id} is no longer available."
                        )
                    )

                if dish.get("restaurant_id") != confirmation_tx["restaurant_id"]:
                    raise HTTPException(
                        status_code=400,
                        detail="Dish restaurant has changed. Please preview again."
                    )

                if not is_dish_allowed(dish, user):
                    raise HTTPException(
                        status_code=403,
                        detail=(
                            f"{dish.get('name', 'This dish')} no longer "
                            "matches your diet or allergen restrictions. "
                            "Please update your cart."
                        )
                    )

                current_price = dish["price"]

                if current_price != preview_price:
                    raise HTTPException(
                        status_code=409,
                        detail=(
                            f"Price of {dish.get('name', 'This dish')} changed "
                            f"from Rs. {preview_price} to Rs. {current_price}. "
                            "Please generate a new order preview."
                        )
                    )

                # Conditional write protection.
                # This modifies only an internal counter, not the menu price.
                price_guard = db["dishes"].update_one(
                    {
                        "id": dish_id,
                        "price": preview_price
                    },
                    {
                        "$inc": {
                            "checkout_validation_version": 1
                        }
                    },
                    session=session
                )

                if price_guard.matched_count != 1:
                    raise HTTPException(
                        status_code=409,
                        detail=(
                            f"Price of {dish.get('name', 'This dish')} "
                            "changed during checkout. "
                            "Please generate a new order preview."
                        )
                    )

                current_total += (
                    current_price * confirmed_item["quantity"]
                )

                current_total_items += confirmed_item["quantity"]

            # 8. Validate authoritative total and budget.
            validate_order_budget(current_total, user)

            if current_total > 2000:
                valid_second_confirmation = db["order_confirmations"].find_one({
                    "confirmation_id": confirmation_id,
                    "user_id": user_id,
                    "high_value_confirmation_token": high_value_confirmation_token,
                    "high_value_confirmation_status": "pending",
                    "high_value_confirmation_expires_at": {"$gt": datetime.now(timezone.utc)}
                }, session=session)
                if not valid_second_confirmation:
                    raise HTTPException(
                        status_code=400,
                        detail="Second confirmation token is invalid, expired, or already used"
                    )

            if current_total != confirmation_tx["total_amount"]:
                raise HTTPException(
                    status_code=409,
                    detail="Order total changed. Please generate a new preview."
                )

            # 9. Consume preview and, for high-value orders, the
            # separate second-confirmation token atomically.
            consume_filter = {
                "confirmation_id": confirmation_id,
                "user_id": user_id,
                "status": "pending",
                "expires_at": {"$gt": datetime.now(timezone.utc)}
            }
            consume_update = {
                "$set": {
                    "status": "used",
                    "used_at": datetime.now(timezone.utc)
                }
            }
            if current_total > 2000:
                consume_filter.update({
                    "high_value_confirmation_token": high_value_confirmation_token,
                    "high_value_confirmation_status": "pending",
                    "high_value_confirmation_expires_at": {"$gt": datetime.now(timezone.utc)}
                })
                consume_update["$set"].update({
                    "high_value_confirmation_status": "used",
                    "high_value_confirmation_used_at": datetime.now(timezone.utc)
                })

            consumed = db["order_confirmations"].update_one(
                consume_filter,
                consume_update,
                session=session
            )

            if consumed.modified_count != 1:
                raise HTTPException(
                    status_code=400,
                    detail="Confirmation ID has already been used or expired"
                )

            # 10. Create the order inside the transaction.
            order_id = str(uuid4())

            order = {
                "order_id": order_id,
                "user_id": user_id,
                "cart_version": expected_version,
                "checkout_id": checkout_id,
                "restaurant_id": confirmation_tx["restaurant_id"],
                "restaurant_name": confirmation_tx["restaurant_name"],
                "delivery_address": confirmation_tx["delivery_address"],
                "items": confirmation_tx["items"],
                "total_items": current_total_items,
                "total_amount": current_total,
                "status": "PLACED",
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc)
            }

            db["orders"].insert_one(
                order,
                session=session
            )

            # 11. Clear cart inside the same transaction.
            cleared = db["carts"].update_one(
                {
                    "user_id": user_id,
                    "cart_version": expected_version,
                    "checkout_in_progress": True,
                    "checkout_id": checkout_id
                },
                {
                    "$set": {
                        "items": [],
                        "checkout_in_progress": False,
                        "updated_at": datetime.now(timezone.utc)
                    },
                    "$unset": {
                        "checkout_id": "",
                        "checkout_started_at": ""
                    },
                    "$inc": {
                        "cart_version": 1
                    }
                },
                session=session
            )

            if cleared.modified_count != 1:
                raise HTTPException(
                    status_code=409,
                    detail="Cart cleanup failed. Transaction will be rolled back."
                )

            return {
                "message": "Order placed successfully",
                "order": format_order_response(order)
            }

        if mongodb.client is None:
            raise RuntimeError("MongoDB client is not connected")

        with mongodb.client.start_session() as session:
            result = session.with_transaction(
                transaction_operation
            )

        return result

    except Exception:
        # If an order already exists for this cart version, return it.
        existing_order = db["orders"].find_one({
            "user_id": user_id,
            "cart_version": expected_version
        })

        if existing_order:
            return {
                "message": "This cart has already been checked out.",
                "order": format_order_response(existing_order)
            }

        # The transaction has aborted, so confirmation remains pending.
        # Release only the checkout lock owned by this request.
        db["carts"].update_one(
            {
                "user_id": user_id,
                "cart_version": expected_version,
                "checkout_in_progress": True,
                "checkout_id": checkout_id
            },
            {
                "$set": {
                    "checkout_in_progress": False,
                    "updated_at": datetime.now(timezone.utc)
                },
                "$unset": {
                    "checkout_id": "",
                    "checkout_started_at": ""
                }
            }
        )

        raise


def track_order(user: dict, order_id: str):
    db = get_database()

    order = db["orders"].find_one(
        {
            "order_id": order_id,
            "user_id": user["user_id"]
        },
        {"_id": 0}
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    return {
        "order_id": order["order_id"],
        "restaurant_name": order["restaurant_name"],
        "items": order["items"],
        "total_amount": order["total_amount"],
        "delivery_address": order["delivery_address"],
        "status": order["status"],
        "created_at": order["created_at"].isoformat(),
        "updated_at": order["updated_at"].isoformat()
    }


def cancel_order(user: dict, order_id: str, reason: str):
    db = get_database()

    order = db["orders"].find_one({
        "order_id": order_id,
        "user_id": user["user_id"]
    })

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    allowed_statuses = ["PLACED", "ACCEPTED"]

    if order["status"] not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Order cannot be cancelled when status is {order['status']}"
        )

    now = datetime.now(timezone.utc)

    result = db["orders"].update_one(
        {
            "order_id": order_id,
            "user_id": user["user_id"],
            "status": {"$in": allowed_statuses}
        },
        {
            "$set": {
                "status": "CANCELLED",
                "cancellation_reason": reason,
                "cancelled_at": now,
                "updated_at": now
            }
        }
    )

    if result.modified_count != 1:
        raise HTTPException(
            status_code=400,
            detail="Order status changed. Cancellation failed."
        )

    return {
        "message": "Order cancelled successfully",
        "order_id": order_id,
        "status": "CANCELLED",
        "cancellation_reason": reason,
        "cancelled_at": now.isoformat()
    }