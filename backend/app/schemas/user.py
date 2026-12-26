
from typing import Literal
from pydantic import BaseModel, Field, field_validator


class UserProfile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=2, max_length=100)
    budget: float = Field(default=500, gt=0)

    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class TokenResponse(BaseModel):
    token: str
    access_token: str
    token_type: str = "bearer"
    user_id: str
    profile: UserProfile


class ProfileUpdate(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] | None = None
    allergens: list[str] | None = None
    city: str | None = Field(default=None, min_length=2, max_length=100)
    budget: float | None = Field(default=None, gt=0)

    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class SignupRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=2, max_length=100)
    budget: float = Field(default=500, gt=0)

    @classmethod
    def __get_validators__(cls):
        yield from super().__get_validators__()

    @classmethod
    def validate_email(cls, value):
        import re
        normalized = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("A valid email address is required")
        return normalized


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)
