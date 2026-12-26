
from datetime import datetime, timezone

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
