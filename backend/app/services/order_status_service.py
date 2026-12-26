
from datetime import datetime, timedelta, timezone
import os

from fastapi import HTTPException

from app.database.mongodb import get_database


ORDER_STATUS_FLOW = {
    "PLACED": "ACCEPTED",
    "ACCEPTED": "PREPARING",
    "PREPARING": "OUT_FOR_DELIVERY",
    "OUT_FOR_DELIVERY": "DELIVERED"
}


def update_order_status(order_id: str, new_status: str, user: dict):

    db = get_database()

    # Step 1: Find order belonging to the current user
    order = db["orders"].find_one({
        "order_id": order_id,
        "user_id": user["user_id"]
    })

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found or access denied"
        )

    # Step 2: Get current status
    current_status = order["status"]

    # Step 3: Find the expected next status
    expected_next_status = ORDER_STATUS_FLOW.get(current_status)

    if expected_next_status is None:
        raise HTTPException(
            status_code=400,
            detail=f"Order cannot progress from {current_status}"
        )

    # Step 4: Validate status transition
    if new_status != expected_next_status:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status transition. Expected {expected_next_status}"
        )

    # Step 5: Update status atomically
    now = datetime.now(timezone.utc)

    result = db["orders"].update_one(
        {
            "order_id": order_id,
            "user_id": user["user_id"],
            "status": current_status
        },
        {
            "$set": {
                "status": new_status,
                "updated_at": now
            }
        }
    )

    if result.modified_count == 0:
        raise HTTPException(
            status_code=409,
            detail="Order status changed. Please try again."
        )

    # Step 6: Return updated status
    return {
        "message": "Order status updated successfully",
        "order_id": order_id,
        "previous_status": current_status,
        "current_status": new_status,
        "updated_at": now.isoformat()
    }



def advance_due_orders(step_seconds: int | None = None):
    """Advance eligible orders one lifecycle step using atomic status updates."""
    db = get_database()
    now = datetime.now(timezone.utc)
    delay = step_seconds or int(os.getenv("ORDER_STATUS_STEP_SECONDS", "30"))
    cutoff = now - timedelta(seconds=max(1, delay))
    advanced = 0

    for current_status, next_status in ORDER_STATUS_FLOW.items():
        due_orders = db["orders"].find(
            {
                "status": current_status,
                "updated_at": {"$lte": cutoff}
            },
            {"_id": 0, "order_id": 1, "user_id": 1}
        )

        for order in due_orders:
            result = db["orders"].update_one(
                {
                    "order_id": order["order_id"],
                    "user_id": order["user_id"],
                    "status": current_status,
                    "updated_at": {"$lte": cutoff}
                },
                {
                    "$set": {
                        "status": next_status,
                        "updated_at": now
                    }
                }
            )
            if result.modified_count == 1:
                advanced += 1

    return advanced
