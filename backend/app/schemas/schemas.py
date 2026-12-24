from pydantic import BaseModel
from datetime import date, datetime
from typing import Optional, List


class MealLogCreate(BaseModel):
    location_id: int
    date: date
    meal_type: str
    is_holiday: bool = False
    has_event: bool = False
    weather: str = "clear"
    menu_item: Optional[str] = None
    actual_count: int
    # US food-prep categories (all in lbs)
    main_prepared_lbs: float
    side_prepared_lbs: float
    starch_prepared_lbs: float
    main_wasted_lbs: float = 0
    side_wasted_lbs: float = 0
    starch_wasted_lbs: float = 0


class MealLogOut(MealLogCreate):
    id: int
    day_of_week: Optional[int]
    total_waste_lbs: float
    predicted_count: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True


class PredictionRequest(BaseModel):
    location_id: int
    date: date
    meal_type: str
    is_holiday: bool = False
    has_event: bool = False
    weather: str = "clear"
    menu_item: Optional[str] = None


class PredictionResponse(BaseModel):
    prediction_date: date
    meal_type: str
    # None until a model has been trained on this organization's own meal logs (no made-up numbers before that)
    predicted_count: Optional[int] = None
    # US food-prep recommendations (all in lbs)
    main_lbs: Optional[float] = None
    side_lbs: Optional[float] = None
    starch_lbs: Optional[float] = None
    confidence_score: Optional[float] = None
    model_source: str = "real"  # "real" or "none" (no model trained on this restaurant's data yet)
    meals_logged: int = 0
    meals_needed: int = 10
    note: Optional[str] = None
    # Set when the date is on the account's holiday calendar (Indian festivals for India) or was ticked
    is_holiday: bool = False
    holiday_name: Optional[str] = None


class FeedbackCreate(BaseModel):
    meal_log_id: int
    actual_count: int
    # US food-waste categories (all in lbs)
    main_wasted_lbs: float
    side_wasted_lbs: float
    starch_wasted_lbs: float
