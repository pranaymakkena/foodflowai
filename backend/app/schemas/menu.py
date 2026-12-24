"""
Menu and recipe management schemas.
"""

from pydantic import BaseModel, Field, field_validator
from typing import Optional, List
from datetime import datetime


class RecipeCreate(BaseModel):
    """One ingredient line of a recipe (quantity per serving)."""
    ingredient_name: str
    quantity: float = Field(ge=0)
    unit: str  # lb, oz, fl oz, gal, each, g, kg, ml, l
    ingredient_id: Optional[int] = None
    # Usable share after trimming/cooking (85 = 85% of purchased quantity is usable)
    yield_pct: float = Field(default=100.0, gt=0, le=100)
    # Extra prep-loss allowance on top of yield
    waste_allowance_pct: float = Field(default=0.0, ge=0, le=100)


class RecipeOut(BaseModel):
    """Recipe response."""
    id: int
    menu_item_id: int
    ingredient_name: str
    quantity: float
    unit: str
    ingredient_id: Optional[int] = None
    yield_pct: Optional[float] = 100.0
    waste_allowance_pct: Optional[float] = 0.0
    created_at: datetime

    class Config:
        from_attributes = True


class MenuItemCreate(BaseModel):
    """Create menu item request."""
    dish_name: str
    category: Optional[str] = None
    serving_size: float
    selling_price: float
    cost_per_serving: float
    expected_servings: Optional[int] = 100
    waste_percentage: float = 5.0
    substitution_group: Optional[str] = Field(default=None, max_length=60)
    # New item with no history: forecast from this item's forecast x scale until it has 28 days of sales
    analog_menu_item_id: Optional[int] = None
    analog_item_scale_factor: float = Field(default=1.0, ge=0.05, le=20)
    # Kitchen batch rules (see app.prep_rules)
    batch_size: float = Field(default=1.0, gt=0, le=10000)
    min_batch: float = Field(default=1.0, gt=0, le=1000)
    shelf_life_hours: float = Field(default=24.0, gt=0, le=2160)
    prep_minutes_per_unit: float = Field(default=0.0, ge=0, le=1440)
    recipes: List[RecipeCreate] = []

    @field_validator("substitution_group")
    @classmethod
    def _group(cls, v):
        return normalize_group(v)


def normalize_group(v: Optional[str]) -> Optional[str]:
    """'  Burgers & Wraps ' -> 'burgers-wraps'. Empty -> None."""
    import re
    if v is None:
        return None
    slug = re.sub(r"[^a-z0-9]+", "-", str(v).strip().lower()).strip("-")
    return slug[:60] or None


class MenuItemUpdate(BaseModel):
    """Partial update of a menu item. Only fields that are sent are changed."""
    dish_name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    category: Optional[str] = None
    serving_size: Optional[float] = Field(default=None, ge=0)
    selling_price: Optional[float] = Field(default=None, ge=0)
    cost_per_serving: Optional[float] = Field(default=None, ge=0)
    expected_servings: Optional[int] = Field(default=None, ge=0)
    waste_percentage: Optional[float] = Field(default=None, ge=0, le=100)
    # Items that substitute for each other; send "" to clear
    substitution_group: Optional[str] = Field(default=None, max_length=60)
    # Send analog_menu_item_id: null to clear the analog
    analog_menu_item_id: Optional[int] = None
    analog_item_scale_factor: Optional[float] = Field(default=None, ge=0.05, le=20)
    # Kitchen batch rules: null leaves a value as it is
    batch_size: Optional[float] = Field(default=None, gt=0, le=10000)
    min_batch: Optional[float] = Field(default=None, gt=0, le=1000)
    shelf_life_hours: Optional[float] = Field(default=None, gt=0, le=2160)
    prep_minutes_per_unit: Optional[float] = Field(default=None, ge=0, le=1440)


class MenuItemOut(BaseModel):
    """Menu item response."""
    id: int
    menu_id: int
    dish_name: str
    category: Optional[str] = None
    # Optional: items added from a starter menu (or by SQL) may not have a serving size or cost yet,
    # and one NULL must not turn the whole list into a 500.
    serving_size: Optional[float] = None
    selling_price: Optional[float] = None
    cost_per_serving: Optional[float] = None
    expected_servings: Optional[int] = None
    waste_percentage: Optional[float] = None
    substitution_group: Optional[str] = None
    analog_menu_item_id: Optional[int] = None
    analog_item_scale_factor: Optional[float] = 1.0
    batch_size: Optional[float] = 1.0
    min_batch: Optional[float] = 1.0
    shelf_life_hours: Optional[float] = 24.0
    prep_minutes_per_unit: Optional[float] = 0.0
    photo_url: Optional[str] = None          # path on the API, e.g. /menu/photos/abc123
    recipes: List[RecipeOut] = []
    created_at: datetime

    class Config:
        from_attributes = True


class MenuCreate(BaseModel):
    """Create menu request."""
    name: str
    location_id: int
    items: List[MenuItemCreate] = []


class MenuOut(BaseModel):
    """Menu response."""
    id: int
    organization_id: int
    location_id: int
    name: str
    items: List[MenuItemOut] = []
    created_at: datetime

    class Config:
        from_attributes = True


class IngredientCreate(BaseModel):
    """Create / update ingredient request."""
    name: str
    unit: str
    unit_cost: float = Field(ge=0)
    supplier: Optional[str] = None
    sku: Optional[str] = None
    pack_size: Optional[float] = Field(default=None, gt=0)       # in the ingredient's unit
    min_order_qty: Optional[float] = Field(default=None, ge=0)
    lead_time_days: Optional[int] = Field(default=None, ge=0, le=60)
    shelf_life_days: Optional[int] = Field(default=None, ge=0)
    storage: Optional[str] = None                                # dry | refrigerated | frozen
    # Vendor rules. An order must be placed order_cutoff_hours before a delivery; delivery_days lists the weekdays
    # (0 = Monday ... 6 = Sunday) the vendor delivers, and empty means no fixed schedule (lead_time_days is used).
    order_cutoff_hours: Optional[float] = Field(default=None, ge=0, le=336)
    delivery_days: Optional[List[int]] = None
    # Same data as supplier and pack_size under the vendor-rule names; either spelling is accepted
    supplier_name: Optional[str] = None
    case_pack_size: Optional[float] = Field(default=None, gt=0)
    # Boxes, bags, cups, lids: required only for pickup and 3PD delivery orders, not for dine-in
    is_packaging: bool = False
    # Local hour the supplier's delivery arrives (order deadlines count back from it)
    delivery_hour: Optional[int] = Field(default=None, ge=0, le=23)

    @field_validator("delivery_days")
    @classmethod
    def _days(cls, v):
        if v is None:
            return None
        if any((not isinstance(d, int)) or d < 0 or d > 6 for d in v):
            raise ValueError("delivery_days must be weekday numbers 0 (Monday) to 6 (Sunday)")
        return sorted(set(v))


def parse_delivery_days(raw) -> Optional[List[int]]:
    """Stored JSON text -> sorted list of weekdays (None when there is no schedule)."""
    if raw is None or raw == "":
        return None
    if isinstance(raw, (list, tuple)):
        days = list(raw)
    else:
        import json
        try:
            days = json.loads(raw)
        except (TypeError, ValueError):
            return None
    days = sorted({int(d) for d in days if isinstance(d, (int, float, str)) and str(d).isdigit() and 0 <= int(d) <= 6})
    return days or None


class IngredientOut(BaseModel):
    """Ingredient response."""
    id: int
    organization_id: int
    name: str
    unit: str
    unit_cost: Optional[float] = None
    supplier: Optional[str] = None
    sku: Optional[str] = None
    pack_size: Optional[float] = None
    min_order_qty: Optional[float] = None
    lead_time_days: Optional[int] = None
    shelf_life_days: Optional[int] = None
    storage: Optional[str] = None
    order_cutoff_hours: Optional[float] = 24.0
    delivery_days: Optional[List[int]] = None
    supplier_name: Optional[str] = None
    case_pack_size: Optional[float] = 1.0
    is_packaging: Optional[bool] = False
    delivery_hour: Optional[int] = 8
    created_at: datetime

    @field_validator("is_packaging", mode="before")
    @classmethod
    def _pack(cls, v):
        return bool(v)

    @field_validator("delivery_days", mode="before")
    @classmethod
    def _parse_days(cls, v):
        return parse_delivery_days(v)

    @field_validator("order_cutoff_hours", mode="before")
    @classmethod
    def _cutoff(cls, v):
        return 24.0 if v is None else v

    class Config:
        from_attributes = True
