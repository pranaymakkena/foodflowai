from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.schemas import FeedbackCreate
from app.models.db_models import MealLog, Feedback, User
from app.middleware import CurrentUser

router = APIRouter(prefix="/feedback", tags=["feedback"])


@router.post("/")
def submit_feedback(
    feedback: FeedbackCreate,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    # Ensure the meal log belongs to this organization (tenant check)
    meal = db.query(MealLog).filter(
        MealLog.id == feedback.meal_log_id,
        MealLog.organization_id == current_user.organization_id,
    ).first()
    if not meal:
        raise HTTPException(status_code=404, detail="Meal log not found")

    meal.actual_count = feedback.actual_count
    meal.main_wasted_lbs = feedback.main_wasted_lbs
    meal.side_wasted_lbs = feedback.side_wasted_lbs
    meal.starch_wasted_lbs = feedback.starch_wasted_lbs
    meal.total_waste_lbs = round(
        feedback.main_wasted_lbs + feedback.side_wasted_lbs + feedback.starch_wasted_lbs,
        2,
    )
    db.commit()
    return {"message": "Feedback recorded successfully", "meal_id": meal.id}


@router.get("/accuracy")
def prediction_accuracy(
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    meals = (
        db.query(MealLog)
        .filter(
            MealLog.organization_id == current_user.organization_id,
            MealLog.predicted_count.isnot(None),
            MealLog.actual_count.isnot(None),
        )
        .all()
    )
    if not meals:
        return {"accuracy": 0, "total": 0, "avg_error_pct": 0}

    errors = [
        abs(m.predicted_count - m.actual_count) / m.actual_count * 100
        for m in meals
        if m.actual_count > 0
    ]
    avg_error = sum(errors) / len(errors)
    return {
        "accuracy": round(100 - avg_error, 1),
        "total": len(meals),
        "avg_error_pct": round(avg_error, 1),
    }
