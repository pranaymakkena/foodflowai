"""
Professional analytics and insights.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import date, timedelta
from typing import Optional
from app.database import get_db
from app.models.db_models import MealLog, Prediction, User
from app.middleware import CurrentUser
from app.markets import estimate_rate_per_lb, format_money, format_weight_from_lbs, market_info, org_market
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error
import numpy as np

router = APIRouter(prefix="/analytics", tags=["analytics"])
MIN_MEAL_LOGS_FOR_ACCURACY = 7


def _dish_backtest_accuracy(db: Session, user: User, location_id: Optional[int]) -> Optional[dict]:
    """
    Dish-level forecast accuracy from each store's latest forecast run: the backtest of the method the run chose,
    on the last 4 weeks of sales. Used when no meal-count predictions have been logged. Stores are combined exactly:
    MAE x n is the total absolute error, total error / WAPE is total units sold, and bias x units is the net error.
    """
    import json
    from sqlalchemy import func
    from app.access import accessible_location_ids
    from app.models.db_models import ForecastRun

    q = db.query(ForecastRun.location_id, func.max(ForecastRun.id)).filter(
        ForecastRun.organization_id == user.organization_id)
    allowed = accessible_location_ids(db, user)
    if location_id is not None:
        if allowed is not None and location_id not in allowed:
            return None
        q = q.filter(ForecastRun.location_id == location_id)
    elif allowed is not None:
        q = q.filter(ForecastRun.location_id.in_(allowed))
    run_ids = [rid for _, rid in q.group_by(ForecastRun.location_id).all()]
    n = abs_err = sold = net = 0.0
    stores = weeks = 0
    for run in db.query(ForecastRun).filter(ForecastRun.id.in_(run_ids)).all() if run_ids else []:
        try:
            bt = (json.loads(run.metrics) if isinstance(run.metrics, str) else (run.metrics or {})).get("backtest") or {}
        except (TypeError, ValueError):
            continue
        m = bt.get(run.method_selected) if isinstance(bt.get(run.method_selected), dict) else None
        if not m or not m.get("n") or m.get("mae") is None or m.get("wape") is None:
            continue                                   # e.g. a new store using another store's forecast
        e = float(m["mae"]) * m["n"]
        if e > 0 and not m["wape"]:
            continue                                   # no units sold in the test window: can't be combined
        units = e / float(m["wape"]) if e > 0 else 0.0  # a perfect backtest adds no error
        n += m["n"]; abs_err += e; sold += units; net += float(m.get("bias_pct") or 0.0) * units
        stores += 1
        weeks = max(weeks, len(bt.get("origins") or []))
    if not n:
        return None
    mae, wape, bias = abs_err / n, (abs_err / sold * 100 if sold else 0.0), net / n
    return {
        "data_points": int(n),
        "mae": round(mae, 2),
        "mape": round(wape, 1),
        "bias": round(bias, 2),
        "metric_label": "WAPE",
        "source": "backtest",
        "stores": stores,
        "interpretation": {
            "mae": f"Per dish per day, forecasts are off by {mae:.1f} plates on average",
            "mape": f"Total error is {wape:.1f}% of plates sold",
            "bias": f"Forecasts {'over' if bias > 0 else 'under'}-estimate by {abs(bias):.1f} plates per dish-day",
        },
        "note": f"Backtest on {weeks or 'several'} weekly windows of recent sales, {stores} store{'s' if stores != 1 else ''}, dish level.",
    }


@router.get("/demand")
def get_demand_analytics(
    location_id: Optional[int] = None,
    days: int = 30,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db)
):
    """Get demand trend analytics."""
    start_date = date.today() - timedelta(days=days)
    
    query = db.query(MealLog).filter(
        MealLog.organization_id == current_user.organization_id,
        MealLog.date >= start_date,
        MealLog.actual_count.isnot(None),
    )
    if location_id is not None:
        query = query.filter(MealLog.location_id == location_id)
    meals = query.order_by(MealLog.date).all()
    
    # Group by meal type
    by_meal = {}
    for meal in ["breakfast", "lunch", "dinner"]:
        meal_logs = [m for m in meals if m.meal_type == meal]
        if meal_logs:
            counts = [m.actual_count for m in meal_logs]
            by_meal[meal] = {
                "count": len(counts),
                "avg": round(sum(counts) / len(counts), 0),
                "min": min(counts),
                "max": max(counts),
                "trend": "up" if counts[-1] > counts[0] else "down" if counts[-1] < counts[0] else "stable",
            }
    
    return {
        "days": days,
        "by_meal": by_meal,
        "total_records": len(meals),
    }


@router.get("/predictions/accuracy")
def get_prediction_accuracy(
    location_id: Optional[int] = None,
    days: int = 30,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db)
):
    """Get prediction accuracy metrics."""
    start_date = date.today() - timedelta(days=days)
    
    query = db.query(MealLog).filter(
        MealLog.organization_id == current_user.organization_id,
        MealLog.date >= start_date,
        MealLog.predicted_count.isnot(None),
        MealLog.actual_count.isnot(None),
    )
    if location_id is not None:
        query = query.filter(MealLog.location_id == location_id)
    meals = query.all()
    
    # A handful of logged meals is not a fair accuracy figure; use the dish-level backtest until there are enough
    if len(meals) < MIN_MEAL_LOGS_FOR_ACCURACY:
        bt = _dish_backtest_accuracy(db, current_user, location_id)
        if bt:
            return bt
    if not meals or len(meals) == 0:
        return {
            "data_points": 0,
            "mae": 0.0,
            "mape": 0.0,
            "bias": 0.0,
            "interpretation": {
                "mae": "No prediction logs in this period yet",
                "mape": "Track meals to calculate accuracy",
                "bias": "System is gathering initial data"
            }
        }
    
    predictions = np.array([m.predicted_count for m in meals])
    actuals = np.array([m.actual_count for m in meals])
    
    mae = float(mean_absolute_error(actuals, predictions))
    mape = float(mean_absolute_percentage_error(actuals, predictions))
    
    differences = predictions - actuals
    bias = float(np.mean(differences))
    
    return {
        "data_points": len(meals),
        "mae": round(mae, 2),
        "mape": round(mape * 100, 2),
        "bias": round(bias, 2),
        "interpretation": {
            "mae": f"On average, predictions are off by {mae:.0f} customers",
            "mape": f"On average, predictions are off by {mape*100:.1f}%",
            "bias": f"Predictions tend to {'over' if bias > 0 else 'under'}-estimate by {abs(bias):.0f} customers"
        }
    }


@router.get("/waste")
def get_waste_analytics(
    location_id: Optional[int] = None,
    days: int = 30,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db)
):
    """Get waste tracking analytics."""
    start_date = date.today() - timedelta(days=days)
    
    query = db.query(MealLog).filter(
        MealLog.organization_id == current_user.organization_id,
        MealLog.date >= start_date,
    )
    if location_id is not None:
        query = query.filter(MealLog.location_id == location_id)
    meals = query.all()
    
    if not meals:
        return {
            "period_days": days,
            "total_waste_lbs": 0.0,
            "total_prepared_lbs": 0.0,
            "waste_percentage": 0.0,
            "by_item": {"main_lbs": 0.0, "side_lbs": 0.0, "starch_lbs": 0.0},
            "top_waste_days": [],
            "target_waste_pct": 5,
            "status": "good"
        }
    
    total_waste = sum(m.total_waste_lbs for m in meals if m.total_waste_lbs)
    total_prepared = (
        sum(m.main_prepared_lbs for m in meals if m.main_prepared_lbs) +
        sum(m.side_prepared_lbs for m in meals if m.side_prepared_lbs) +
        sum(m.starch_prepared_lbs for m in meals if m.starch_prepared_lbs)
    )
    
    waste_pct = (total_waste / total_prepared * 100) if total_prepared > 0 else 0
    
    main_wasted = sum(m.main_wasted_lbs for m in meals if m.main_wasted_lbs)
    side_wasted = sum(m.side_wasted_lbs for m in meals if m.side_wasted_lbs)
    starch_wasted = sum(m.starch_wasted_lbs for m in meals if m.starch_wasted_lbs)
    
    by_date = {}
    for meal in meals:
        if meal.total_waste_lbs:
            date_key = meal.date.isoformat()
            if date_key not in by_date:
                by_date[date_key] = 0
            by_date[date_key] += meal.total_waste_lbs
    
    top_waste_days = sorted(by_date.items(), key=lambda x: x[1], reverse=True)[:5]
    
    return {
        "period_days": days,
        "total_waste_lbs": round(total_waste, 2),
        "total_prepared_lbs": round(total_prepared, 2),
        "waste_percentage": round(waste_pct, 1),
        "by_item": {
            "main_lbs": round(main_wasted, 2),
            "side_lbs": round(side_wasted, 2),
            "starch_lbs": round(starch_wasted, 2),
        },
        "top_waste_days": top_waste_days,
        "target_waste_pct": 5,
        "status": "good" if waste_pct <= 5 else "needs_improvement" if waste_pct <= 10 else "critical",
    }


@router.get("/food-cost")
def get_food_cost_analytics(
    location_id: Optional[int] = None,
    days: int = 30,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db)
):
    """Get food cost analytics."""
    start_date = date.today() - timedelta(days=days)
    
    query = db.query(MealLog).filter(
        MealLog.organization_id == current_user.organization_id,
        MealLog.date >= start_date,
        MealLog.actual_count.isnot(None),
    )
    if location_id is not None:
        query = query.filter(MealLog.location_id == location_id)
    meals = query.all()
    market = org_market(db, current_user.organization_id)
    currency = market_info(market)["currency"]

    if not meals:
        return {
            "currency": currency,
            "period_days": days,
            "total_meals": 0,
            "total_cost_estimated_usd": 0.0,
            "cost_per_meal_usd": 0.0,
            "breakdown": {"main_cost_usd": 0.0, "side_cost_usd": 0.0, "starch_cost_usd": 0.0},
            "note": "Log meals to see food cost calculations."
        }

    total_meals = sum(m.actual_count for m in meals if m.actual_count)
    main_lbs    = sum(m.main_prepared_lbs   for m in meals if m.main_prepared_lbs)
    side_lbs    = sum(m.side_prepared_lbs    for m in meals if m.side_prepared_lbs)
    starch_lbs  = sum(m.starch_prepared_lbs  for m in meals if m.starch_prepared_lbs)

    # Estimated rates per lb in the organization's currency (₹/kg for India, converted)
    main_cost   = main_lbs   * estimate_rate_per_lb(market, "main")
    side_cost    = side_lbs    * estimate_rate_per_lb(market, "side")
    starch_cost  = starch_lbs * estimate_rate_per_lb(market, "starch")
    total_cost = main_cost + side_cost + starch_cost

    cost_per_meal = total_cost / total_meals if total_meals > 0 else 0

    return {
        "currency": currency,
        "period_days": days,
        "total_meals": total_meals,
        "total_cost_estimated_usd": round(total_cost, 2),
        "cost_per_meal_usd": round(cost_per_meal, 2),
        "breakdown": {
            "main_cost_usd":   round(main_cost, 2),
            "side_cost_usd":   round(side_cost, 2),
            "starch_cost_usd": round(starch_cost, 2),
        },
        "note": f"Costs are estimates in {currency}. Configure actual prices in menu settings."
    }


@router.get("/summary")
def get_analytics_summary(
    location_id: Optional[int] = None,
    days: int = 30,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db)
):
    """Get overall analytics summary."""
    start_date = date.today() - timedelta(days=days)
    
    query = db.query(MealLog).filter(
        MealLog.organization_id == current_user.organization_id,
        MealLog.date >= start_date,
    )
    if location_id is not None:
        query = query.filter(MealLog.location_id == location_id)
    meals = query.all()
    market = org_market(db, current_user.organization_id)
    currency = market_info(market)["currency"]

    if not meals:
        return {
            "currency": currency,
            "period": f"Last {days} days",
            "total_records": 0,
            "total_meals_served": 0,
            "total_waste_lbs": 0.0,
            "waste_percentage": 0.0,
            "estimated_waste_cost_usd": 0.0,
            "prediction_efficiency": "No data",
            "key_insights": [
                "No meal records logged yet for this period.",
                "Use Quick Entry or Meal Log to start recording daily meals."
            ]
        }
    
    total_meals = sum(m.actual_count for m in meals if m.actual_count)
    total_waste = sum(m.total_waste_lbs for m in meals if m.total_waste_lbs)
    
    waste_cost = round(total_waste * estimate_rate_per_lb(market, "waste"), 2)
    return {
        "currency": currency,
        "period": f"Last {days} days",
        "total_records": len(meals),
        "total_meals_served": total_meals,
        "total_waste_lbs": round(total_waste, 2),
        "waste_percentage": round((total_waste / total_meals * 100) if total_meals > 0 else 0, 1),
        "estimated_waste_cost_usd": waste_cost,     # in the organization's currency (field name is historical)
        "prediction_efficiency": "Not enough data" if len(meals) < 7 else "Calculate from accuracy",
        "key_insights": [
            f"Served {total_meals} meals in the period",
            f"Wasted {format_weight_from_lbs(total_waste, market)} ({(total_waste/total_meals*100) if total_meals > 0 else 0:.1f}%)",
            f"Estimated waste value: {format_money(waste_cost, currency)}",
            "Focus on reducing waste to improve margins",
        ]
    }
