import pandas as pd
from datetime import date

WEATHER_MAP = {"clear": 0, "cloudy": 1, "rainy": 2}
MEAL_MAP = {"breakfast": 0, "lunch": 1, "dinner": 2}

FEATURE_COLS = [
    "day_of_week",
    "month",
    "week_of_year",
    "is_weekend",
    "meal_type",
    "is_holiday",
    "has_event",
    "weather",
    "lag_1",
    "lag_7",
    "rolling_7_mean",
]


MEAL_DEFAULTS = {"breakfast": 160, "lunch": 380, "dinner": 260}

def build_features(
    date_val: date,
    meal_type: str,
    is_holiday: bool,
    has_event: bool,
    weather: str,
    lag_1=None,
    lag_7=None,
    rolling_7=None,
) -> dict:
    default = MEAL_DEFAULTS.get(meal_type, 300)
    d = pd.Timestamp(date_val)
    return {
        "day_of_week": d.dayofweek,
        "month": d.month,
        "week_of_year": int(d.isocalendar().week),
        "is_weekend": int(d.dayofweek >= 5),
        "meal_type": MEAL_MAP.get(meal_type, 1),
        "is_holiday": int(is_holiday),
        "has_event": int(has_event),
        "weather": WEATHER_MAP.get(weather, 0),
        "lag_1": lag_1 if lag_1 is not None else default,
        "lag_7": lag_7 if lag_7 is not None else default,
        "rolling_7_mean": rolling_7 if rolling_7 is not None else default,
    }
