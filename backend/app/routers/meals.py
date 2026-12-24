from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from typing import List
from pydantic import BaseModel
import pandas as pd
import io
from datetime import datetime

from app.database import get_db
from app.schemas.schemas import MealLogCreate, MealLogOut
from app.models.db_models import MealLog, User, Location
from app.middleware import CurrentUser
from app import storage as neon_storage

router = APIRouter(prefix="/meals", tags=["meals"])


# ─── Sales Upload ──────────────────────────────────────────────────────────

class SalesUploadResult(BaseModel):
    rows_parsed: int
    rows_saved: int
    rows_skipped: int
    errors: List[str]
    message: str


REQUIRED_UPLOAD_COLS = {"date", "meal_type", "actual_count"}
OPTIONAL_UPLOAD_COLS = {
    "location_id", "menu_item", "is_holiday", "has_event", "weather",
    "main_prepared_lbs", "side_prepared_lbs", "starch_prepared_lbs",
    "main_wasted_lbs", "side_wasted_lbs", "starch_wasted_lbs",
}


def _parse_sales_file(contents: bytes, filename: str) -> pd.DataFrame:
    fname = filename.lower()
    if fname.endswith(".xlsx") or fname.endswith(".xls"):
        df = pd.read_excel(io.BytesIO(contents))
    elif fname.endswith(".csv"):
        df = pd.read_csv(io.BytesIO(contents))
    else:
        raise ValueError("Unsupported file type. Upload a .csv or .xlsx file.")
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    return df


@router.post("/upload", response_model=SalesUploadResult)
async def upload_sales_csv(
    file: UploadFile = File(...),
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    """
    Bulk-upload historical sales / meal-log data from a CSV or XLSX file.

    Required columns (case-insensitive):
      date         – YYYY-MM-DD  (e.g. 2026-10-15)
      meal_type    – breakfast | lunch | dinner
      actual_count – integer number of meals served

    Optional columns:
      location_id          – integer (defaults to first location)
      menu_item            – text name of the dish
      is_holiday           – TRUE / FALSE  (default FALSE)
      has_event            – TRUE / FALSE  (default FALSE)
      weather              – clear | cloudy | rainy  (default clear)
      main_prepared_lbs    – float (main / entree prepared)
      side_prepared_lbs    – float (sides / vegetables prepared)
      starch_prepared_lbs  – float (bread / starches prepared)
      main_wasted_lbs      – float (main / entree wasted)
      side_wasted_lbs      – float (sides / vegetables wasted)
      starch_wasted_lbs    – float (bread / starches wasted)

    Duplicate rows (same date + meal_type + location_id) are skipped.
    """
    contents = await file.read()
    from app.uploads import validate_upload
    validate_upload(contents, file.filename or "")
    try:
        df = _parse_sales_file(contents, file.filename)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # Archive the raw upload to Neon Object Storage (best-effort)
    _ts = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
    _storage_key = f"uploads/sales/org-{current_user.organization_id}/{_ts}_{file.filename}"
    neon_storage.upload_file(_storage_key, contents, content_type=file.content_type or "application/octet-stream")

    # Create import job record
    from app.models.db_models import ImportJob, ImportJobStatus
    import_job = ImportJob(
        organization_id=current_user.organization_id,
        source="csv_sales",
        original_filename=file.filename,
        storage_key=_storage_key,
        status=ImportJobStatus.PROCESSING,
        rows_total=len(df),
        started_at=datetime.utcnow(),
        created_by_user_id=current_user.id,
    )
    db.add(import_job)
    db.flush()

    # Validate required columns
    missing = REQUIRED_UPLOAD_COLS - set(df.columns)
    if missing:
        raise HTTPException(
            status_code=422,
            detail=f"Missing required columns: {', '.join(sorted(missing))}. "
                   f"Required: date, meal_type, actual_count",
        )

    # Resolve default location for this org
    first_location = (
        db.query(Location)
        .filter(Location.organization_id == current_user.organization_id)
        .first()
    )
    default_location_id = first_location.id if first_location else None
    allowed_location_ids = {
        l.id for l in db.query(Location).filter(Location.organization_id == current_user.organization_id).all()
    }
    if default_location_id is None:
        raise HTTPException(status_code=400, detail="Add a location before importing sales.")

    rows_saved = 0
    rows_skipped = 0
    errors: List[str] = []

    for idx, row in df.iterrows():
        row_num = idx + 2  # spreadsheet row (1-indexed header + 1)
        try:
            raw_date = pd.to_datetime(row["date"]).date()
            meal_type = str(row["meal_type"]).strip().lower()
            if meal_type not in ("breakfast", "lunch", "dinner"):
                errors.append(f"Row {row_num}: meal_type must be breakfast/lunch/dinner, got '{meal_type}'")
                rows_skipped += 1
                continue

            actual_count = int(row["actual_count"])
            location_id = int(row.get("location_id", default_location_id) or default_location_id)
            if location_id not in allowed_location_ids:
                errors.append(f"Row {row_num}: location {location_id} does not belong to your organization")
                rows_skipped += 1
                continue

            # Skip duplicate
            exists = db.query(MealLog).filter(
                MealLog.organization_id == current_user.organization_id,
                MealLog.date == raw_date,
                MealLog.meal_type == meal_type,
                MealLog.location_id == location_id,
            ).first()
            if exists:
                rows_skipped += 1
                continue

            def _bool(val, default=False):
                if pd.isna(val) or val == "":
                    return default
                return str(val).strip().lower() in ("true", "1", "yes")

            def _float(val, default=0.0):
                try:
                    return float(val) if not pd.isna(val) else default
                except Exception:
                    return default

            def _int(val, default=0):
                try:
                    return int(val) if not pd.isna(val) else default
                except Exception:
                    return default

            main_wasted    = _float(row.get("main_wasted_lbs", 0))
            side_wasted     = _float(row.get("side_wasted_lbs", 0))
            starch_wasted   = _float(row.get("starch_wasted_lbs", 0))
            total_waste     = main_wasted + side_wasted + starch_wasted

            log = MealLog(
                organization_id   = current_user.organization_id,
                location_id       = location_id,
                date              = raw_date,
                meal_type         = meal_type,
                day_of_week       = pd.Timestamp(raw_date).dayofweek,
                is_holiday        = _bool(row.get("is_holiday")),
                has_event         = _bool(row.get("has_event")),
                weather           = str(row.get("weather", "clear") or "clear").strip().lower(),
                menu_item         = str(row.get("menu_item", "") or "").strip() or None,
                actual_count      = actual_count,
                main_prepared_lbs   = _float(row.get("main_prepared_lbs", 0)),
                side_prepared_lbs   = _float(row.get("side_prepared_lbs", 0)),
                starch_prepared_lbs = _float(row.get("starch_prepared_lbs", 0)),
                main_wasted_lbs     = main_wasted,
                side_wasted_lbs      = side_wasted,
                starch_wasted_lbs   = starch_wasted,
                total_waste_lbs    = round(total_waste, 2),
            )
            db.add(log)
            rows_saved += 1

        except Exception as exc:
            errors.append(f"Row {row_num}: {str(exc)}")
            rows_skipped += 1
            continue

    db.commit()

    # Update import job
    import json
    import_job.rows_imported = rows_saved
    import_job.rows_skipped = rows_skipped
    import_job.rows_failed = len(errors)
    import_job.rows_total = len(df)
    import_job.status = ImportJobStatus.COMPLETED if not errors else ImportJobStatus.PARTIAL
    import_job.completed_at = datetime.utcnow()
    import_job.error_log = json.dumps(errors[:50]) if errors else None
    db.commit()

    return SalesUploadResult(
        rows_parsed  = len(df),
        rows_saved   = rows_saved,
        rows_skipped = rows_skipped,
        errors       = errors[:20],  # cap at 20 error messages
        message      = (
            f"Imported {rows_saved} records successfully."
            + (f" Skipped {rows_skipped} (duplicates or invalid)." if rows_skipped else "")
            + (" Use 'Retrain Model' to update predictions with new data." if rows_saved >= 10 else "")
        ),
    )


@router.post("/", response_model=MealLogOut)
def create_meal_log(
    meal: MealLogCreate,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db)
):
    """Create a meal log entry."""
    d = pd.Timestamp(meal.date)
    total_waste = meal.main_wasted_lbs + meal.side_wasted_lbs + meal.starch_wasted_lbs
    db_meal = MealLog(
        organization_id=current_user.organization_id,
        **meal.model_dump(),
        day_of_week=d.dayofweek,
        total_waste_lbs=round(total_waste, 2),
    )
    db.add(db_meal)
    db.commit()
    db.refresh(db_meal)
    return db_meal


@router.get("/", response_model=List[MealLogOut])
def list_meals(
    skip: int = 0,
    limit: int = 50,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db)
):
    """List meal logs for current organization."""
    return (
        db.query(MealLog)
        .filter(MealLog.organization_id == current_user.organization_id)
        .order_by(MealLog.date.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/{meal_id}", response_model=MealLogOut)
def get_meal(
    meal_id: int,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db)
):
    """Get a specific meal log."""
    meal = db.query(MealLog).filter(
        MealLog.id == meal_id,
        MealLog.organization_id == current_user.organization_id
    ).first()
    if not meal:
        raise HTTPException(status_code=404, detail="Meal log not found")
    return meal

