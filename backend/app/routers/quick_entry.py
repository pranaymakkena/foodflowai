"""
Quick daily entry for mobile/fast data input.
Targets: <60 seconds to enter today's data.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import date
import math
from typing import Optional, List, Tuple
from pydantic import BaseModel
from app.database import get_db
from app.models.db_models import MealLog, User, Prediction, MenuItem, Menu, Location
from app.markets import format_weight_from_lbs, org_market
from app.middleware import CurrentUser
from app.ml.model import predict, count_to_quantities
from app.ml.features import build_features
import pandas as pd

router = APIRouter(prefix="/quick-entry", tags=["quick-entry"])


class QuickEntryRequest(BaseModel):
    """Minimal quick entry request."""
    location_id: Optional[int] = None
    meal: str  # breakfast, lunch, dinner
    expected_customers: int
    actual_customers: int
    menu_item: Optional[str] = None
    special_event: str = "none"  # none, wedding, corporate, festival, etc.
    weather: str = "clear"  # auto-filled in frontend
    notes: str = ""


class PreparationItem(BaseModel):
    name: str
    category: str = "main"
    servings: int
    quantity_lbs: Optional[float] = None      # only when the dish has a serving size
    display_value: Optional[str] = None
    icon: str = "🍽️"


class QuickEntryResponse(BaseModel):
    """Quick entry response with prediction."""
    meal_log_id: int
    prediction_id: Optional[int] = None
    expected_customers: int
    actual_customers: int
    # Only set once a model has been trained on this restaurant's own meal logs
    predicted_count: Optional[int] = None
    confidence: Optional[float] = None
    prediction_note: Optional[str] = None
    meals_logged: int = 0
    meals_needed: int = 10
    preparation_items: List[PreparationItem] = []
    prep_note: Optional[str] = None
    message: str


def get_dish_icon(name: str, category: str = "") -> str:
    n = (name or "").lower()
    c = (category or "").lower()
    if any(w in n for w in ["burrito", "wrap"]): return "🌯"
    if any(w in n for w in ["taco", "quesadilla", "fajita"]): return "🌮"
    if any(w in n for w in ["pizza"]): return "🍕"
    if any(w in n for w in ["burger", "slider"]): return "🍔"
    if any(w in n for w in ["steak", "beef", "ribeye", "brisket"]): return "🥩"
    if any(w in n for w in ["chicken", "wings", "poultry", "turkey"]): return "🍗"
    if any(w in n for w in ["fries", "potato", "chips", "wedges"]): return "🍟"
    if any(w in n for w in ["pasta", "spaghetti", "noodle", "alfredo", "penne", "lasagna"]): return "🍝"
    if any(w in n for w in ["salad", "greens", "caesar"]): return "🥗"
    if any(w in n for w in ["soup", "chili", "chowder", "broth", "ramen"]): return "🍲"
    if any(w in n for w in ["sandwich", "sub", "panini", "toast"]): return "🥪"
    if any(w in n for w in ["rice", "biryani", "fried rice", "pilaf", "bowl"]): return "🍚"
    if any(w in n for w in ["fish", "salmon", "shrimp", "seafood", "tuna"]): return "🍤"
    if any(w in n for w in ["curry", "stew", "tikka"]): return "🍛"
    if any(w in n for w in ["pancake", "waffle"]): return "🥞"
    if any(w in n for w in ["egg", "omelette"]): return "🍳"
    if any(w in n for w in ["dessert", "cake", "cookie", "pie", "brownie"]): return "🍰"
    if any(w in n for w in ["coffee", "latte"]): return "☕"
    if any(w in n for w in ["juice", "smoothie", "drink", "beverage"]): return "🥤"
    if c in ("beverage", "drink"): return "🥤"
    if c in ("dessert", "sweet"): return "🍰"
    if c in ("side", "appetizer"): return "🍟"
    if c in ("salad",): return "🥗"
    return "🍽️"


def _calculate_preparation_items(
    db: Session,
    organization_id: int,
    location_id: int,
    selected_item: Optional[str] = None,
) -> Tuple[List[PreparationItem], Optional[str]]:
    """
    Tomorrow's prep from the store's own item forecast (with promo / spike overrides applied): servings per dish, plus
    a weight only where the dish has a serving size entered. Nothing is estimated: with no forecast the list is empty
    and the note says what to do.
    """
    from datetime import timedelta
    from app.demand_adjust import effective_forecasts
    from app.markets import format_weight_from_lbs, org_market
    from app.requirements_calc import menu_items_for_location
    from app.us_calendar import local_today

    loc = db.query(Location).filter(Location.id == location_id, Location.organization_id == organization_id).first()
    tomorrow = local_today(loc.timezone if loc else None) + timedelta(days=1)
    rows = effective_forecasts(db, organization_id, location_id, tomorrow, tomorrow)
    if selected_item:
        rows = [r for r in rows if r["menu_item_name"].strip().lower() == selected_item.strip().lower()]
    rows = [r for r in rows if r["predicted_qty"] > 0]
    if not rows:
        what = f"for {selected_item}" if selected_item else "for tomorrow"
        return [], (f"No forecast {what} yet, so there is no prep list to show. Import your item sales, then update the "
                    "forecast on the Forecast page.")
    market = org_market(db, organization_id)
    menu = menu_items_for_location(db, organization_id, location_id)
    items: List[PreparationItem] = []
    for r in sorted(rows, key=lambda r: -r["predicted_qty"]):
        servings = max(1, math.ceil(r["predicted_qty"]))
        mi = menu.get(r["menu_item_name"].strip().lower())
        sz = (mi.serving_size or 0.0) if mi else 0.0
        weight_lbs = None
        if sz > 0:   # entered by the restaurant: grams above 30, otherwise ounces
            weight_lbs = round(servings * (sz / 453.592 if sz > 30 else sz / 16.0), 3)
        items.append(PreparationItem(
            name=r["menu_item_name"], category=(mi.category if mi and mi.category else "main"), servings=servings,
            quantity_lbs=weight_lbs, display_value=format_weight_from_lbs(weight_lbs, market) if weight_lbs else None,
            icon=get_dish_icon(r["menu_item_name"], mi.category if mi and mi.category else "main")))
    return items, None

@router.post("/", response_model=QuickEntryResponse)
def quick_entry(
    req: QuickEntryRequest,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db)
):
    """
    Fast data entry: record expected/actual customers and get prep recommendation.
    
    Process:
    1. Record meal log
    2. Generate prediction
    3. Convert to quantities
    4. Calculate preparation for user's actual menu items
    5. Return all in one response
    
    Optimized for mobile: <60 seconds
    """
    today = date.today()
    d = pd.Timestamp(today)
    
    # Resolve location_id if omitted (a supplied one must be accessible to this user)
    loc_id = req.location_id
    if loc_id:
        from app.access import get_location_or_404
        get_location_or_404(db, current_user, loc_id)
    if not loc_id:
        found_loc = db.query(Location).filter(Location.organization_id == current_user.organization_id).first()
        loc_id = found_loc.id if found_loc else 1

    # Create meal log
    meal_log = MealLog(
        organization_id=current_user.organization_id,
        location_id=loc_id,
        date=today,
        meal_type=req.meal,
        day_of_week=d.dayofweek,
        is_holiday=False,
        has_event=(req.special_event != "none"),
        event_type=req.special_event if req.special_event != "none" else None,
        weather=req.weather,
        menu_item=req.menu_item if req.menu_item else None,
        predicted_count=req.expected_customers,
        actual_count=req.actual_customers,
        main_prepared_lbs=0,   # prep tracked via preparation_items
        side_prepared_lbs=0,
        starch_prepared_lbs=0,
    )
    db.add(meal_log)
    db.flush()
    
    # Generate prediction for actual customers (for next time)
    from app.routers.predictions import _get_lag_features
    lag_1, lag_7, rolling_7 = _get_lag_features(db, req.meal, current_user.organization_id)
    
    features = build_features(
        today,
        req.meal,
        is_holiday=False,
        has_event=(req.special_event != "none"),
        weather=req.weather,
        lag_1=lag_1,
        lag_7=lag_7,
        rolling_7=rolling_7,
    )
    
    predicted_count, confidence, source = predict(features, org_id=current_user.organization_id)
    prediction = None
    if source == "real":
        quantities = count_to_quantities(predicted_count, req.meal)
        prediction = Prediction(
            organization_id=current_user.organization_id,
            location_id=loc_id,
            prediction_date=today,
            meal_type=req.meal,
            predicted_count=predicted_count,
            confidence_score=confidence,
            model_source="real",
            **quantities,
        )
        db.add(prediction)
    else:
        # The starter model is trained on made-up data, so its number is neither shown nor saved
        predicted_count = confidence = None
    db.commit()
    
    # Auto-retrain when we hit milestones (30, 60, 100, 150+ records)
    try:
        total_logs = db.query(MealLog).filter(
            MealLog.organization_id == current_user.organization_id,
            MealLog.actual_count.isnot(None),
        ).count()
        if total_logs in (10, 30, 60, 100, 150, 200, 300) or (total_logs > 300 and total_logs % 100 == 0):
            from app.routers.predictions import _do_retrain
            _do_retrain(current_user.organization_id, db)
    except Exception:
        pass  # Never fail a quick entry because of retrain
    
    # Tomorrow's prep comes from the store's own item forecast; nothing is estimated when there isn't one
    prep_items, prep_note = _calculate_preparation_items(
        db=db,
        organization_id=current_user.organization_id,
        location_id=loc_id,
        selected_item=req.menu_item,
    )
    logged = db.query(MealLog).filter(MealLog.organization_id == current_user.organization_id,
                                      MealLog.actual_count.isnot(None)).count()

    # Calculate variance
    variance = req.actual_customers - req.expected_customers
    variance_pct = (variance / req.expected_customers * 100) if req.expected_customers > 0 else 0
    
    # Generate message
    if abs(variance) <= 5:
        message = "✓ Demand estimate was accurate"
    elif variance > 0:
        message = f"📈 More demand than expected (+{variance}, +{variance_pct:.0f}%)"
    else:
        message = f"📉 Less demand than expected ({variance}, {variance_pct:.0f}%)"
    
    return QuickEntryResponse(
        meal_log_id=meal_log.id,
        prediction_id=prediction.id if prediction is not None else None,
        expected_customers=req.expected_customers,
        actual_customers=req.actual_customers,
        predicted_count=predicted_count,
        confidence=confidence,
        prediction_note=None if predicted_count is not None else (
            f"No prediction yet: it needs a model trained on your own meal history ({min(logged, 10)} of 10 meals "
            "logged so far)." if logged < 10 else
            f"{logged} meals logged. Press Retrain Model on the Predictions page to start predicting."),
        meals_logged=logged,
        preparation_items=prep_items,
        prep_note=prep_note,
        message=message,
    )


@router.get("/today/{location_id}")
def get_today_summary(
    location_id: Optional[int] = None,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db)
):
    """Get quick summary for today at a location."""
    from app.access import get_location_or_404
    get_location_or_404(db, current_user, location_id)
    today = date.today()
    
    meals = db.query(MealLog).filter(
        MealLog.organization_id == current_user.organization_id,
        MealLog.location_id == location_id,
        MealLog.date == today,
    ).all()
    
    predictions = db.query(Prediction).filter(
        Prediction.organization_id == current_user.organization_id,
        Prediction.location_id == location_id,
        Prediction.prediction_date == today,
    ).all()
    
    return {
        "date": today.isoformat(),
        "location_id": location_id,
        "meal_count": len(meals),
        "prediction_count": len(predictions),
        "meals": [
            {
                "meal_type": m.meal_type,
                "expected": m.predicted_count,
                "actual": m.actual_count,
                "recorded": m.actual_count is not None
            }
            for m in meals
        ],
        "predictions": [
            {
                "meal_type": p.meal_type,
                "predicted_count": p.predicted_count,
                "confidence": p.confidence_score
            }
            for p in predictions
        ]
    }
