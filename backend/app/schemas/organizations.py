"""
Organization and multi-tenant schemas.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

US_TIMEZONES = [
    "America/New_York",
    "America/Chicago",
    "America/Denver",
    "America/Los_Angeles",
    "America/Anchorage",
    "Pacific/Honolulu",
]

US_BUSINESS_TYPES = [
    "independent_restaurant",
    "restaurant_group",
    "franchise_operator",
    "franchise_hq",
    "cafe_chain",
    "qsr",          # quick-service restaurant
    "fast_casual",
    "other",
]


class LocationCreate(BaseModel):
    """Create / update location request."""
    name: str
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None           # 2-letter US state code
    zip_code: Optional[str] = None
    phone: Optional[str] = None
    timezone: str = "America/New_York"
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    # Until this store has 28 days of sales, forecast from the analog store's forecast x scale
    analog_location_id: Optional[int] = None
    analog_scale_factor: Optional[float] = Field(default=1.0, ge=0.05, le=20)   # null = leave as is
    avg_daily_meals: Optional[int] = None
    operating_days: str = "Monday,Tuesday,Wednesday,Thursday,Friday"
    operating_hours: Optional[str] = None  # JSON string
    meal_periods: str = "breakfast,lunch,dinner"
    region_id: Optional[int] = None
    is_active: bool = True


class LocationOut(BaseModel):
    """Location response."""
    id: int
    organization_id: int
    name: str
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None
    phone: Optional[str] = None
    # Optional: rows created outside the API (SQL, older versions) may have NULLs here,
    # and a single NULL must not turn the whole locations list into a 500.
    timezone: Optional[str] = "America/New_York"
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    analog_location_id: Optional[int] = None
    analog_scale_factor: Optional[float] = 1.0
    avg_daily_meals: Optional[int] = None
    operating_days: Optional[str] = None
    operating_hours: Optional[str] = None
    meal_periods: Optional[str] = "breakfast,lunch,dinner"
    region_id: Optional[int] = None
    is_active: Optional[bool] = True
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class OrganizationCreate(BaseModel):
    """Create organization request."""
    name: str
    business_type: Optional[str] = None
    business_type_detail: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None
    country: str = "US"
    website: Optional[str] = None
    stated_location_count: int = 1


class OrganizationUpdate(BaseModel):
    """Update organization fields."""
    name: Optional[str] = None
    business_type: Optional[str] = None
    business_type_detail: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None
    country: Optional[str] = None
    website: Optional[str] = None
    logo_url: Optional[str] = None
    stated_location_count: Optional[int] = None


class OrganizationOut(BaseModel):
    """Organization response."""
    id: int
    name: str
    business_type: Optional[str] = None
    business_type_detail: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    zip_code: Optional[str] = None
    country: str = "US"
    website: Optional[str] = None
    logo_url: Optional[str] = None
    stated_location_count: int = 1
    created_at: datetime
    locations: List[LocationOut] = []

    class Config:
        from_attributes = True


class UserInviteRequest(BaseModel):
    """Invite user to organization."""
    email: str
    full_name: str
    role: str = "manager"           # owner | admin | manager | staff
    location_ids: Optional[List[int]] = None   # restrict to these locations (managers/staff)


class UserInviteResponse(BaseModel):
    """User invitation response."""
    id: int
    email: str
    full_name: str
    role: str
    created_at: datetime

    class Config:
        from_attributes = True


class RegionCreate(BaseModel):
    """Create a region (franchise area)."""
    name: str
    description: Optional[str] = None
    manager_user_id: Optional[int] = None


class RegionOut(BaseModel):
    """Region response."""
    id: int
    organization_id: int
    name: str
    description: Optional[str] = None
    manager_user_id: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True
