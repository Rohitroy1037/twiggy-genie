from pydantic import BaseModel
from typing import Optional


class RestaurantResponse(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: str
    rating: float
    is_open: bool
    price_band: str


class RestaurantSearchFilters(BaseModel):
    city: Optional[str] = None
    cuisine: Optional[str] = None
    min_rating: Optional[float] = None
    max_price: Optional[float] = None