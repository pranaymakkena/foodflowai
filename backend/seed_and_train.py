"""
One-time setup script: seeds the database with 365 days of sample data
and trains the XGBoost prediction model.

Usage:
    cd backend
    python seed_and_train.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from app.database import SessionLocal, engine, Base
from app.models.db_models import MealLog
from app.ml.generate_data import generate_sample_data
from app.ml.model import train_model
import pandas as pd


def main():
    print("=" * 50)
    print("  Food Demand Predictor — Setup & Train")
    print("=" * 50)

    print("\n[1/3] Creating database tables...")
    Base.metadata.create_all(bind=engine)
    print("      Tables ready.")

    db = SessionLocal()
    existing = db.query(MealLog).count()

    if existing > 0:
        print(f"\n[2/3] Database already contains {existing} records — skipping seed.")
    else:
        print("\n[2/3] Generating 365 days of sample meal data...")
        df = generate_sample_data(365)
        records = []
        for _, row in df.iterrows():
            records.append(
                MealLog(
                    date=row["date"],
                    meal_type=row["meal_type"],
                    day_of_week=int(row["day_of_week"]),
                    is_holiday=bool(row["is_holiday"]),
                    has_event=bool(row["has_event"]),
                    weather=row["weather"],
                    menu_item=row["menu_item"],
                    actual_count=int(row["actual_count"]),
                    main_prepared_lbs=float(row["main_prepared_lbs"]),
                    side_prepared_lbs=float(row["side_prepared_lbs"]),
                    starch_prepared_lbs=float(row["starch_prepared_lbs"]),
                    main_wasted_lbs=float(row["main_wasted_lbs"]),
                    side_wasted_lbs=float(row["side_wasted_lbs"]),
                    starch_wasted_lbs=float(row["starch_wasted_lbs"]),
                    total_waste_lbs=float(row["total_waste_lbs"]),
                )
            )
        db.bulk_save_objects(records)
        db.commit()
        print(f"      Inserted {len(records)} meal records.")

    print("\n[3/3] Training XGBoost model on all meal data...")
    db = SessionLocal()
    meals = db.query(MealLog).filter(MealLog.actual_count.isnot(None)).all()
    df_train = pd.DataFrame(
        [
            {
                "date": m.date,
                "meal_type": m.meal_type,
                "day_of_week": m.day_of_week,
                "is_holiday": int(m.is_holiday or 0),
                "has_event": int(m.has_event or 0),
                "weather": m.weather or "clear",
                "actual_count": m.actual_count,
            }
            for m in meals
        ]
    )
    model, mae = train_model(df_train)
    print(f"\n✅  All done! Model saved to ml_model.pkl")
    print(f"    Mean Absolute Error: {mae:.1f} students")
    print("\nStart the API server with:")
    print("    uvicorn app.main:app --reload --port 8000\n")


if __name__ == "__main__":
    main()
