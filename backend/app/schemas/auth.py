"""
Authentication request/response schemas.
"""

from pydantic import BaseModel, EmailStr, field_validator, model_validator
from typing import Optional
from datetime import datetime
from app.models.db_models import UserRole
import re

# Allowed business types — matches US restaurant market
VALID_BUSINESS_TYPES = {
    "independent_restaurant",
    "restaurant_group",
    "franchise_operator",
    "franchise_hq",
    "cafe_chain",
    "qsr",
    "fast_casual",
    "other",
    # Legacy values kept for backward compat
    "restaurant", "hotel", "cafeteria", "cloud_kitchen", "catering", "healthcare",
}


def _strip(v: str) -> str:
    """Strip leading/trailing whitespace from any string field."""
    return v.strip() if isinstance(v, str) else v


class SignupRequest(BaseModel):
    """User signup request — US restaurant market."""
    email: EmailStr
    password: str
    full_name: str
    business_name: str
    business_type: Optional[str] = None
    # US-market fields (optional at signup, collected in onboarding wizard)
    country: str = "US"
    location_count: int = 1  # number of locations

    @field_validator("full_name", "business_name", mode="before")
    @classmethod
    def strip_strings(cls, v):
        return _strip(v)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v):
        if len(v) < 2:
            raise ValueError("Full name must be at least 2 characters")
        if len(v) > 100:
            raise ValueError("Full name must be at most 100 characters")
        return v

    @field_validator("business_name")
    @classmethod
    def validate_business_name(cls, v):
        if len(v) < 2:
            raise ValueError("Business name must be at least 2 characters")
        if len(v) > 200:
            raise ValueError("Business name must be at most 200 characters")
        return v

    @field_validator("business_type")
    @classmethod
    def validate_business_type(cls, v):
        if v is not None and v not in VALID_BUSINESS_TYPES:
            raise ValueError(f"Invalid business type. Must be one of: {', '.join(sorted(VALID_BUSINESS_TYPES))}")
        return v

    @field_validator("password")
    @classmethod
    def validate_password(cls, v):
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        if len(v) > 128:
            raise ValueError("Password must be at most 128 characters")
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r"[0-9]", v):
            raise ValueError("Password must contain at least one digit")
        return v


class SignupResponse(BaseModel):
    """Signup response with token."""
    user_id: int
    email: str
    full_name: str
    organization_id: int
    role: UserRole
    access_token: str
    token_type: str = "bearer"
    refresh_token: Optional[str] = None
    expires_in: Optional[int] = None
    email_verified: bool = False
    market: str = "US"
    currency: str = "USD"
    has_locations: bool = False
    first_location_id: Optional[int] = None
    is_platform_admin: bool = False
    language: Optional[str] = None
    dev_verification_token: Optional[str] = None


class LoginRequest(BaseModel):
    """User login request."""
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def validate_password_length(cls, v):
        if len(v) > 128:
            raise ValueError("Invalid credentials")
        return v


class LoginResponse(BaseModel):
    """Login response with token."""
    user_id: int
    email: str
    full_name: str
    organization_id: int
    role: UserRole
    access_token: str
    token_type: str = "bearer"
    refresh_token: Optional[str] = None
    expires_in: Optional[int] = None
    email_verified: bool = False
    market: str = "US"
    currency: str = "USD"
    has_locations: bool = False
    first_location_id: Optional[int] = None
    is_platform_admin: bool = False
    language: Optional[str] = None
    dev_verification_token: Optional[str] = None


class RefreshTokenRequest(BaseModel):
    """Refresh token request."""
    refresh_token: str


class UserOut(BaseModel):
    """User response."""
    id: int
    email: str
    full_name: str
    organization_id: int
    role: UserRole
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class ChangePasswordRequest(BaseModel):
    """Change password request."""
    current_password: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v):
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        if len(v) > 128:
            raise ValueError("Password must be at most 128 characters")
        if not re.search(r"[A-Z]", v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r"[0-9]", v):
            raise ValueError("Password must contain at least one digit")
        return v
