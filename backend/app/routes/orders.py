
from fastapi import APIRouter, Depends

from app.schemas.order import (
    OrderPreviewRequest,
    PlaceOrderRequest,
    CancelOrderRequest
)

from app.services.order_service import (
    preview_order,
    place_order,
    track_order,
    cancel_order,
    confirm_high_value_order
)

from app.services.order_status_service import update_order_status

from app.utils.dependencies import get_current_user


router = APIRouter()


# Preview order
@router.post("/preview")
def preview_order_route(
    order_data: OrderPreviewRequest,
    current_user: dict = Depends(get_current_user)
):
    preview = preview_order(
        user=current_user,
        delivery_address=order_data.delivery_address
    )

    return {
        "message": "Order preview generated successfully",
        "preview": preview
    }



# Record the user's separate second confirmation for orders above Rs. 2000.
@router.post("/confirm-high-value")
def confirm_high_value_order_route(
    order_data: PlaceOrderRequest,
    current_user: dict = Depends(get_current_user)
):
    return confirm_high_value_order(
        user=current_user,
        confirmation_id=order_data.confirmation_id
    )


# Place order
@router.post("/place")
def place_order_route(
    order_data: PlaceOrderRequest,
    current_user: dict = Depends(get_current_user)
):
    order = place_order(
        user=current_user,
        confirmation_id=order_data.confirmation_id,
        high_value_confirmation_token=order_data.high_value_confirmation_token
    )

    return order


# Track order
@router.get("/{order_id}")
def track_order_route(
    order_id: str,
    current_user: dict = Depends(get_current_user)
):
    order = track_order(
        user=current_user,
        order_id=order_id
    )

    return {
        "message": "Order details fetched successfully",
        "order": order
    }


# Cancel order
@router.post("/{order_id}/cancel")
def cancel_order_route(
    order_id: str,
    cancel_data: CancelOrderRequest,
    current_user: dict = Depends(get_current_user)
):
    result = cancel_order(
        user=current_user,
        order_id=order_id,
        reason=cancel_data.reason
    )

    return result


# Update order status
@router.patch("/{order_id}/status")
def update_order_status_route(
    order_id: str,
    new_status: str,
    current_user: dict = Depends(get_current_user)
):
    result = update_order_status(
        order_id=order_id,
        new_status=new_status.upper(),
        user=current_user
    )

    return result
