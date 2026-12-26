
from fastapi import APIRouter, Depends

from app.schemas.cart import (
    AddToCartRequest,
    UpdateCartItemRequest
)

from app.services.cart_service import (
    add_item_to_cart,
    get_user_cart,
    update_cart_item,
    remove_cart_item
)

from app.utils.dependencies import get_current_user

router = APIRouter()


@router.post("/items")
def add_cart_item(
    cart_data: AddToCartRequest,
    current_user: dict = Depends(get_current_user)
):
    cart = add_item_to_cart(
        user=current_user,
        dish_id=cart_data.dish_id,
        quantity=cart_data.quantity
    )

    return {
        "message": "Item added to cart successfully",
        "cart": cart
    }


@router.get("")
def view_cart(
    current_user: dict = Depends(get_current_user)
):
    cart = get_user_cart(current_user)

    return {
        "message": "Cart fetched successfully",
        "cart": cart
    }


@router.put("/items/{dish_id}")
def update_cart_item_route(
    dish_id: str,
    cart_data: UpdateCartItemRequest,
    current_user: dict = Depends(get_current_user)
):
    cart = update_cart_item(
        user=current_user,
        dish_id=dish_id,
        quantity=cart_data.quantity
    )

    return {
        "message": "Cart item updated successfully",
        "cart": cart
    }


@router.delete("/items/{dish_id}")
def delete_cart_item(
    dish_id: str,
    current_user: dict = Depends(get_current_user)
):
    cart = remove_cart_item(
        user=current_user,
        dish_id=dish_id
    )

    return {
        "message": "Cart item removed successfully",
        "cart": cart
    }
