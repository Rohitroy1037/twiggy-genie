
from pydantic import BaseModel, Field


class OrderPreviewRequest(BaseModel):
    delivery_address: str = Field(min_length=5, max_length=300)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=1)
    additional_confirmation: bool = False


class CancelOrderRequest(BaseModel):
    reason: str = Field(default="User requested cancellation", max_length=300)
