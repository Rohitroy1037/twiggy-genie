
from pydantic import BaseModel, Field


class AddToCartRequest(BaseModel):
    dish_id: str = Field(min_length=1)
    quantity: int = Field(default=1, ge=1, le=20)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=1, le=20)


class CartItemResponse(BaseModel):
    dish_id: str
    restaurant_id: str
    name: str
    quantity: int
    price: float
    subtotal: float
