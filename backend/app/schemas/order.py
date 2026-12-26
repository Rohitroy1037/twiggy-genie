
from pydantic import BaseModel, Field


class OrderPreviewRequest(BaseModel):
    delivery_address: str = Field(min_length=5, max_length=300)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=1)
    high_value_confirmation_token: str | None = None


class CancelOrderRequest(BaseModel):
    reason: str = Field(default="User requested cancellation", max_length=300)
