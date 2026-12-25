"""
Flexible import wizard backend.

Endpoints:
  POST /importer/preview          — parse a file, detect columns, return sample rows
  POST /importer/validate-mapping — validate a user-supplied column mapping
  POST /importer/confirm          — apply mapping and import data
  GET  /importer/templates        — list downloadable sample templates
  GET  /importer/templates/{name} — download a specific sample template (CSV)
"""

import io
import json
import logging
import difflib
import re
from datetime import datetime, date
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware import CurrentUser
from app.models.db_models import (
    ImportJob, ImportJobStatus, Ingredient, Inventory,
    MealLog, MenuItem, Menu, User, Location,
)
from app import storage as neon_storage
from app.access import get_location_or_404, require_feature

router = APIRouter(prefix="/importer", tags=["importer"])
logger = logging.getLogger("uvicorn.error")

# ---------------------------------------------------------------------------
# Column detection: canonical name → list of likely raw column names
# ---------------------------------------------------------------------------

COLUMN_ALIASES: Dict[str, List[str]] = {
    # Sales / meal logs
    "date":                 ["date", "sale_date", "sales_date", "business_date", "transaction_date", "day", "order_date"],
    "meal_type":            ["meal_type", "meal", "period", "daypart", "service", "meal period"],
    "actual_count":         ["actual_count", "count", "covers", "guests", "pax", "transactions", "orders", "qty", "quantity"],
    "menu_item":            ["menu_item", "item", "item_name", "menu_item_name", "product", "product_name",
                             "dish", "name", "description"],
    "location_id":          ["location_id", "location", "store", "site", "branch", "store_id"],
    "is_holiday":           ["is_holiday", "holiday", "public_holiday"],
    "has_event":            ["has_event", "event", "special_event"],
    "weather":              ["weather", "weather_condition"],
    # Prepared / wasted quantities on a meal log. The header says the unit: *_lbs (or no unit) = pounds,
    # *_kg = kilograms (converted to pounds on import, which is how they are stored).
    "main_prepared":        ["main_prepared_lbs", "main_prepared_kg", "main_prepared"],
    "side_prepared":        ["side_prepared_lbs", "side_prepared_kg", "side_prepared"],
    "starch_prepared":      ["starch_prepared_lbs", "starch_prepared_kg", "starch_prepared"],
    "main_wasted":          ["main_wasted_lbs", "main_wasted_kg", "main_wasted"],
    "side_wasted":          ["side_wasted_lbs", "side_wasted_kg", "side_wasted"],
    "starch_wasted":        ["starch_wasted_lbs", "starch_wasted_kg", "starch_wasted"],
    # Inventory
    "current_stock":        ["current_stock", "stock", "quantity_on_hand", "qty_on_hand", "on_hand", "balance"],
    "reorder_level":        ["reorder_level", "reorder_point", "min_stock", "minimum", "par"],
    "avg_daily_usage":      ["avg_daily_usage", "daily_usage", "usage", "consumption"],
    "unit_cost":            ["unit_cost", "cost", "price", "unit_price", "cost_per_unit"],
    "supplier":             ["supplier", "vendor", "supplier_name"],
    "unit":                 ["unit", "uom", "unit_of_measure", "measure"],
    "name":                 ["name", "ingredient", "ingredient_name", "item_name", "description"],
    # Menu
    "dish_name":            ["dish_name", "name", "item_name", "product", "menu_item", "dish"],
    "category":             ["category", "type", "meal_category", "group", "section"],
    "selling_price":        ["selling_price", "price", "sale_price", "menu_price", "retail_price"],
    "cost_per_serving":     ["cost_per_serving", "food_cost", "cost", "unit_cost"],
    "serving_size":         ["serving_size", "size", "portion", "portion_size"],
    # Item-level sales (POS item reports)
    "quantity":             ["quantity", "qty", "qty_sold", "units", "units_sold", "sold", "item_qty", "count",
                             "quantity_sold", "items_sold"],
    "daypart":              ["daypart", "meal_type", "meal", "period", "service", "day_part"],
    "revenue":              ["revenue", "net_sales", "gross_sales", "sales", "amount", "total", "net_amount"],
    # Sales channel: Petpooja "Order Type" (Dine In / Pick Up / Delivery), Square / Toast "Dining Option", etc.
    "channel":              ["channel", "order_type", "sales_channel", "dining_option", "fulfillment_type",
                             "service_type", "order_mode"],
    # Where the order came from: Petpooja "Order From" / "Sub Order Type" (Zomato, Swiggy, ...)
    "order_source":         ["order_from", "order_source", "sub_order_type", "source", "aggregator", "platform"],
}

# Marketplaces whose orders leave as delivery (India and US)
DELIVERY_PLATFORMS = ("zomato", "swiggy", "magicpin", "ondc", "dunzo", "eatsure", "uber eats", "ubereats", "doordash",
                      "grubhub", "postmates", "deliveroo", "foodpanda", "talabat")


_ISO_DATE = re.compile(r"^\s*\d{4}-\d{1,2}-\d{1,2}")


def parse_day(value) -> date:
    """
    A date from an import file. YYYY-MM-DD is read as written; anything else is read day first (DD-MM-YYYY,
    DD/MM/YYYY, DD.MM.YYYY, '05 Nov 2026'), as Indian billing software and FoodFlow AI templates write dates.
    Excel date cells arrive as timestamps and are used as they are.
    """
    if isinstance(value, pd.Timestamp):
        return value.date()
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if _ISO_DATE.match(text):
        return pd.to_datetime(text, yearfirst=True).date()
    return pd.to_datetime(text, dayfirst=True).date()


def normalize_channel(order_type, source=None) -> str:
    """POS order type / source -> ALL | DINE_IN | PICKUP | DELIVERY_3PD. Unknown values stay ALL (no breakdown)."""
    def text(v):
        return "" if v is None or (isinstance(v, float) and pd.isna(v)) else str(v).strip().lower()
    src, t = text(source), text(order_type)
    joined = f"{t} {src}"
    if any(p in joined for p in DELIVERY_PLATFORMS):
        return "DELIVERY_3PD"
    words = joined.replace("-", " ").replace("_", " ")
    if any(k in words for k in ("dine in", "dinein", "dine", "table", "eat in", "for here")):
        return "DINE_IN"
    if any(k in words for k in ("pick up", "pickup", "takeaway", "take away", "takeout", "take out", "parcel",
                                "to go", "togo", "carry out", "carryout")):
        return "PICKUP"
    if "deliver" in words:
        return "DELIVERY_3PD"
    return "ALL"

# Which canonical columns are required for each import type
REQUIRED_COLS: Dict[str, List[str]] = {
    "csv_sales":     ["date", "meal_type", "actual_count"],
    "csv_inventory": ["name", "unit", "current_stock", "reorder_level", "avg_daily_usage"],
    "csv_menu":      ["dish_name"],
    "csv_item_sales": ["date", "menu_item", "quantity"],
}

# ---------------------------------------------------------------------------
# Pending-upload storage: Neon Object Storage when configured, local temp dir otherwise
# (one App Service instance, so preview and confirm hit the same disk).
# ---------------------------------------------------------------------------
import hashlib as _hashlib
import os as _os
import tempfile as _tempfile

_LOCAL_DIR = _os.path.join(_tempfile.gettempdir(), "foodsavo_pending_uploads")


def _local_path(key: str) -> str:
    return _os.path.join(_LOCAL_DIR, _hashlib.sha256(key.encode()).hexdigest())


def _stash(key: str, data: bytes, content_type: Optional[str]) -> None:
    if neon_storage.upload_file(key, data, content_type=content_type or "application/octet-stream"):
        return
    _os.makedirs(_LOCAL_DIR, exist_ok=True)
    with open(_local_path(key), "wb") as fh:
        fh.write(data)


def _fetch(key: str) -> Optional[bytes]:
    data = neon_storage.download_file(key)
    if data:
        return data
    path = _local_path(key)
    if _os.path.exists(path):
        with open(path, "rb") as fh:
            return fh.read()
    return None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_bytes(contents: bytes, filename: str) -> pd.DataFrame:
    fn = filename.lower()
    if fn.endswith((".xlsx", ".xls")):
        df = pd.read_excel(io.BytesIO(contents))
    elif fn.endswith(".csv"):
        df = pd.read_csv(io.BytesIO(contents))
    else:
        raise ValueError("Unsupported file type. Upload a .csv or .xlsx file.")
    df.columns = [str(c).strip().lower().replace(" ", "_").replace("-", "_") for c in df.columns]
    return df


def _match_score(raw: str, alias: str) -> float:
    """1.0 exact; 0.9 when every word of the alias appears in the header (e.g. 'date' in
    'business_date'); otherwise fuzzy similarity if it is close enough."""
    if raw == alias:
        return 1.0
    raw_words, alias_words = set(raw.split("_")), set(alias.split("_"))
    if alias_words <= raw_words:
        # Prefer headers with fewer extra words: 'item' beats 'item_category' for menu_item
        return 0.9 - 0.02 * len(raw_words - alias_words)
    ratio = difflib.SequenceMatcher(None, raw, alias).ratio()
    return ratio * 0.85 if ratio >= 0.8 else 0.0


# Words that make a header a different field even if it contains an alias word
_EXCLUDE_WORDS = {"menu_item": {"category", "id", "group", "modifier"}, "date": {"time"},
                  "quantity": {"refund", "void"}, "revenue": {"tax", "tip", "discount"}}


def _detect_mapping(raw_cols: List[str], import_type: str) -> Dict[str, Optional[str]]:
    """Auto-detect which raw column maps to each canonical column. Users can override in the UI."""
    mapping: Dict[str, Optional[str]] = {}
    raw_norm = [c.lower().replace(" ", "_") for c in raw_cols]
    for canonical, aliases in COLUMN_ALIASES.items():
        best, best_score = None, 0.0
        for raw in raw_norm:
            if _EXCLUDE_WORDS.get(canonical, set()) & set(raw.split("_")):
                continue
            score = max(_match_score(raw, a) for a in aliases)
            if score > best_score:
                best, best_score = raw, score
        mapping[canonical] = best if best_score >= 0.7 else None
    return mapping


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class PreviewResponse(BaseModel):
    import_type: str
    filename: str
    total_rows: int
    detected_columns: List[str]
    suggested_mapping: Dict[str, Optional[str]]
    required_columns: List[str]
    sample_rows: List[Dict[str, Any]]
    upload_key: str   # Neon storage key — passed back to /confirm


class MappingValidationResult(BaseModel):
    valid: bool
    missing_required: List[str]
    warnings: List[str]
    sample_transformed: List[Dict[str, Any]]


class ConfirmImportRequest(BaseModel):
    upload_key: str
    import_type: str           # csv_sales | csv_inventory | csv_menu
    mapping: Dict[str, str]    # canonical → raw_column_name
    location_id: Optional[int] = None
    skip_errors: bool = True


class ConfirmImportResponse(BaseModel):
    import_job_id: int
    rows_parsed: int
    rows_imported: int
    rows_skipped: int
    rows_failed: int
    errors: List[str]
    message: str


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/preview")
async def preview_import(
    import_type: str = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(CurrentUser()),
):
    """
    Step 1 of the import wizard.
    Parses the file, detects columns, suggests a mapping, returns sample rows.
    Does NOT write to the database.
    Archives the file to Neon Object Storage for use in /confirm.
    """
    if import_type not in REQUIRED_COLS:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown import_type. Must be one of: {', '.join(REQUIRED_COLS.keys())}"
        )

    contents = await file.read()
    from app.uploads import validate_upload, check_row_count
    validate_upload(contents, file.filename or "")

    # Parse
    try:
        df = _parse_bytes(contents, file.filename or "upload.csv")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        raise HTTPException(status_code=400, detail="Could not read this file. Check that it's a valid CSV or Excel file.")
    check_row_count(len(df))

    if len(df) == 0:
        raise HTTPException(status_code=400, detail="File contains no data rows.")

    # Archive to Neon Object Storage so /confirm can retrieve it without re-upload
    ts = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
    upload_key = f"imports/pending/org-{current_user.organization_id}/{import_type}/{ts}_{file.filename}"
    _stash(upload_key, contents, file.content_type)

    detected_cols = list(df.columns)
    suggested_mapping = _detect_mapping(detected_cols, import_type)
    required = REQUIRED_COLS[import_type]

    # Sample rows — first 5 rows as list of dicts
    sample = df.head(5).fillna("").to_dict(orient="records")

    return PreviewResponse(
        import_type=import_type,
        filename=file.filename or "upload",
        total_rows=len(df),
        detected_columns=detected_cols,
        suggested_mapping=suggested_mapping,
        required_columns=required,
        sample_rows=sample,
        upload_key=upload_key,
    )


@router.post("/validate-mapping", response_model=MappingValidationResult)
async def validate_mapping(
    upload_key: str = Form(...),
    import_type: str = Form(...),
    mapping_json: str = Form(...),  # JSON string of {canonical: raw_col}
    current_user: User = Depends(CurrentUser()),
):
    """
    Step 2 of the import wizard — validate the user's column mapping before committing.
    Returns a preview of what the first 3 rows will look like after transformation.
    """
    if not upload_key.startswith(f"imports/pending/org-{current_user.organization_id}/"):
        raise HTTPException(status_code=404, detail="Upload not found. Please re-upload your file.")
    try:
        mapping: Dict[str, str] = json.loads(mapping_json)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="mapping_json must be valid JSON.")

    # Try to retrieve the file
    file_bytes = _fetch(upload_key)
    if not file_bytes:
        raise HTTPException(
            status_code=404,
            detail="Upload not found. Please re-upload your file.",
        )

    df = _parse_bytes(file_bytes, upload_key.split("/")[-1])
    required = REQUIRED_COLS.get(import_type, [])
    missing = [c for c in required if mapping.get(c) not in df.columns]
    warnings = []

    # Build sample transformed rows
    sample_rows = []
    for _, row in df.head(3).iterrows():
        transformed = {}
        for canonical, raw_col in mapping.items():
            if raw_col and raw_col in row:
                transformed[canonical] = row[raw_col]
        sample_rows.append(transformed)

    return MappingValidationResult(
        valid=len(missing) == 0,
        missing_required=missing,
        warnings=warnings,
        sample_transformed=sample_rows,
    )


@router.post("/confirm", response_model=ConfirmImportResponse)
async def confirm_import(
    req: ConfirmImportRequest,
    current_user: User = Depends(require_feature("csv_import")),
    db: Session = Depends(get_db),
):
    """
    Step 3 — apply the mapping and write data to the database.
    Creates an ImportJob record for tracking.
    """
    if req.import_type not in REQUIRED_COLS:
        raise HTTPException(status_code=400, detail="Unknown import_type.")

    file_bytes = _fetch(req.upload_key)
    if not file_bytes:
        raise HTTPException(status_code=404, detail="Upload not found. Please re-upload.")

    filename = req.upload_key.split("/")[-1]
    df = _parse_bytes(file_bytes, filename)

    # Validate required columns are mapped
    required = REQUIRED_COLS[req.import_type]
    missing = [c for c in required if req.mapping.get(c) not in df.columns]
    if missing:
        raise HTTPException(
            status_code=422,
            detail=f"Required columns not mapped: {', '.join(missing)}"
        )

    # Resolve default location (and make sure a supplied one belongs to this org)
    loc_id = req.location_id
    if loc_id:
        get_location_or_404(db, current_user, loc_id)
    # Pending uploads are namespaced per org; refuse keys that belong to someone else
    if not req.upload_key.startswith(f"imports/pending/org-{current_user.organization_id}/"):
        raise HTTPException(status_code=404, detail="Upload not found. Please re-upload.")
    if not loc_id:
        first_loc = db.query(Location).filter(
            Location.organization_id == current_user.organization_id
        ).first()
        loc_id = first_loc.id if first_loc else 1

    # Create import job
    import_job = ImportJob(
        organization_id=current_user.organization_id,
        location_id=loc_id,
        source=req.import_type,
        original_filename=filename,
        storage_key=req.upload_key,
        status=ImportJobStatus.PROCESSING,
        rows_total=len(df),
        started_at=datetime.utcnow(),
        created_by_user_id=current_user.id,
    )
    db.add(import_job)
    db.flush()

    rows_imported = 0
    rows_skipped = 0
    errors: List[str] = []

    # Route to appropriate importer
    if req.import_type == "csv_sales":
        rows_imported, rows_skipped, errors = _import_sales(
            df, req.mapping, current_user.organization_id, loc_id, db
        )
    elif req.import_type == "csv_inventory":
        rows_imported, rows_skipped, errors = _import_inventory(
            df, req.mapping, current_user.organization_id, loc_id, db
        )
    elif req.import_type == "csv_menu":
        rows_imported, rows_skipped, errors = _import_menu(
            df, req.mapping, current_user.organization_id, loc_id, db
        )
    elif req.import_type == "csv_item_sales":
        rows_imported, rows_skipped, errors = _import_item_sales(
            df, req.mapping, current_user.organization_id, loc_id, db, import_job.id
        )

    # Finalize import job
    import_job.rows_imported = rows_imported
    import_job.rows_skipped = rows_skipped
    import_job.rows_failed = len(errors)
    import_job.status = (
        ImportJobStatus.COMPLETED if not errors else
        ImportJobStatus.PARTIAL if rows_imported > 0 else
        ImportJobStatus.FAILED
    )
    import_job.completed_at = datetime.utcnow()
    import_job.error_log = json.dumps(errors[:50]) if errors else None
    db.commit()

    return ConfirmImportResponse(
        import_job_id=import_job.id,
        rows_parsed=len(df),
        rows_imported=rows_imported,
        rows_skipped=rows_skipped,
        rows_failed=len(errors),
        errors=errors[:20],
        message=(
            f"Imported {rows_imported} of {len(df)} rows."
            + (f" {rows_skipped} skipped (duplicates)." if rows_skipped else "")
            + (f" {len(errors)} errors." if errors else "")
        ),
    )


# ---------------------------------------------------------------------------
# Type-specific importers
# ---------------------------------------------------------------------------

def _bool_col(val, default=False) -> bool:
    if pd.isna(val) or val == "":
        return default
    return str(val).strip().lower() in ("true", "1", "yes", "y")


def _float_col(val, default=0.0) -> float:
    try:
        return float(val) if not pd.isna(val) else default
    except Exception:
        return default


def _import_sales(
    df: pd.DataFrame,
    mapping: Dict[str, str],
    org_id: int,
    loc_id: int,
    db: Session,
) -> tuple:
    rows_imported = 0
    rows_skipped = 0
    errors: List[str] = []

    def col(name):
        raw = mapping.get(name)
        return raw if raw and raw in df.columns else None

    def weight_lbs(row, name):
        """Prepared/wasted amount in pounds; columns named *_kg are converted."""
        raw = col(name)
        if not raw:
            return 0.0
        val = _float_col(row.get(raw))
        return round(val / 0.45359237, 3) if "kg" in raw.split("_") else val

    for idx, row in df.iterrows():
        row_num = idx + 2
        try:
            date_col = col("date")
            meal_col = col("meal_type")
            count_col = col("actual_count")

            raw_date = parse_day(row[date_col])
            meal_type = str(row[meal_col]).strip().lower()
            if meal_type not in ("breakfast", "lunch", "dinner"):
                # Try to infer from common patterns
                words = set(meal_type.replace("-", " ").replace("_", " ").split())
                if words & {"breakfast", "brunch", "morning", "am"}:
                    meal_type = "breakfast"
                elif words & {"lunch", "noon", "midday"}:
                    meal_type = "lunch"
                elif words & {"dinner", "evening", "supper", "pm", "night"}:
                    meal_type = "dinner"
                else:
                    errors.append(f"Row {row_num}: meal_type '{meal_type}' not recognized")
                    rows_skipped += 1
                    continue

            actual_count = int(float(row[count_col]))

            # Resolve location_id from mapping if present; it must belong to this org
            row_loc_id = loc_id
            if col("location_id") and not pd.isna(row[col("location_id")]):
                row_loc_id = int(float(row[col("location_id")]))
                if not db.query(Location.id).filter(
                    Location.id == row_loc_id, Location.organization_id == org_id
                ).first():
                    errors.append(f"Row {row_num}: location {row_loc_id} does not belong to your organization")
                    rows_skipped += 1
                    continue

            # Dedup
            exists = db.query(MealLog).filter(
                MealLog.organization_id == org_id,
                MealLog.date == raw_date,
                MealLog.meal_type == meal_type,
                MealLog.location_id == row_loc_id,
            ).first()
            if exists:
                rows_skipped += 1
                continue

            menu_item_val = str(row[col("menu_item")]).strip() if col("menu_item") and not pd.isna(row.get(col("menu_item"), "")) else None

            log = MealLog(
                organization_id=org_id,
                location_id=row_loc_id,
                date=raw_date,
                meal_type=meal_type,
                day_of_week=pd.Timestamp(raw_date).dayofweek,
                is_holiday=_bool_col(row.get(col("is_holiday"), False)) if col("is_holiday") else False,
                has_event=_bool_col(row.get(col("has_event"), False)) if col("has_event") else False,
                weather=str(row.get(col("weather"), "clear") or "clear").strip().lower() if col("weather") else "clear",
                menu_item=menu_item_val,
                actual_count=actual_count,
                main_prepared_lbs=weight_lbs(row, "main_prepared"),
                side_prepared_lbs=weight_lbs(row, "side_prepared"),
                starch_prepared_lbs=weight_lbs(row, "starch_prepared"),
                main_wasted_lbs=weight_lbs(row, "main_wasted"),
                side_wasted_lbs=weight_lbs(row, "side_wasted"),
                starch_wasted_lbs=weight_lbs(row, "starch_wasted"),
                total_waste_lbs=0,
            )
            log.total_waste_lbs = round(log.main_wasted_lbs + log.side_wasted_lbs + log.starch_wasted_lbs, 2)
            db.add(log)
            db.flush()  # session has autoflush off; make this row visible to the dedup check
            rows_imported += 1
        except Exception as exc:
            errors.append(f"Row {row_num}: {exc}")
            rows_skipped += 1

    db.flush()
    return rows_imported, rows_skipped, errors


def _import_inventory(
    df: pd.DataFrame,
    mapping: Dict[str, str],
    org_id: int,
    loc_id: int,
    db: Session,
) -> tuple:
    rows_imported = 0
    rows_skipped = 0
    errors: List[str] = []
    from app.markets import org_market
    default_unit = "kg" if org_market(db, org_id) == "IN" else "lbs"   # used only when the file has no unit column

    def col(name):
        raw = mapping.get(name)
        return raw if raw and raw in df.columns else None

    for idx, row in df.iterrows():
        row_num = idx + 2
        try:
            name_val = str(row[col("name")]).strip()
            unit_val = str(row[col("unit")] or default_unit).strip() if col("unit") else default_unit
            current_stock = _float_col(row[col("current_stock")])
            reorder_level = _float_col(row[col("reorder_level")])
            avg_daily = _float_col(row[col("avg_daily_usage")])
            unit_cost = _float_col(row[col("unit_cost")]) if col("unit_cost") else None
            supplier = str(row[col("supplier")]).strip() if col("supplier") and not pd.isna(row.get(col("supplier"), "")) else None

            if not name_val or name_val.lower() in ("nan", "none", ""):
                rows_skipped += 1
                continue

            # Upsert ingredient
            ingredient = db.query(Ingredient).filter(
                Ingredient.organization_id == org_id,
                Ingredient.name == name_val,
            ).first()
            if not ingredient:
                ingredient = Ingredient(
                    organization_id=org_id,
                    name=name_val,
                    unit=unit_val,
                    unit_cost=unit_cost,
                    supplier=supplier,
                )
                db.add(ingredient)
                db.flush()
            else:
                if unit_cost is not None:
                    ingredient.unit_cost = unit_cost
                if supplier:
                    ingredient.supplier = supplier

            # Upsert inventory
            inv = db.query(Inventory).filter(
                Inventory.location_id == loc_id,
                Inventory.ingredient_id == ingredient.id,
            ).first()
            if inv:
                inv.current_stock = current_stock
                inv.reorder_level = reorder_level
                inv.avg_daily_usage = avg_daily
            else:
                inv = Inventory(
                    organization_id=org_id,
                    location_id=loc_id,
                    ingredient_id=ingredient.id,
                    current_stock=current_stock,
                    reorder_level=reorder_level,
                    avg_daily_usage=avg_daily,
                )
                db.add(inv)
                db.flush()

            rows_imported += 1
        except Exception as exc:
            errors.append(f"Row {row_num}: {exc}")
            rows_skipped += 1

    db.flush()
    return rows_imported, rows_skipped, errors


def _import_menu(
    df: pd.DataFrame,
    mapping: Dict[str, str],
    org_id: int,
    loc_id: int,
    db: Session,
) -> tuple:
    rows_imported = 0
    rows_skipped = 0
    errors: List[str] = []

    def col(name):
        raw = mapping.get(name)
        return raw if raw and raw in df.columns else None

    # Ensure a menu exists for this location
    menu = db.query(Menu).filter(
        Menu.organization_id == org_id,
        Menu.location_id == loc_id,
    ).first()
    if not menu:
        menu = Menu(
            organization_id=org_id,
            location_id=loc_id,
            name="Imported Menu",
        )
        db.add(menu)
        db.flush()

    for idx, row in df.iterrows():
        row_num = idx + 2
        try:
            dish_name = str(row[col("dish_name")]).strip()
            if not dish_name or dish_name.lower() in ("nan", "none", ""):
                rows_skipped += 1
                continue

            # Dedup by dish_name within menu
            exists = db.query(MenuItem).filter(
                MenuItem.menu_id == menu.id,
                MenuItem.dish_name == dish_name,
            ).first()
            if exists:
                rows_skipped += 1
                continue

            category = str(row[col("category")] or "main").strip().lower() if col("category") else "main"
            selling_price = _float_col(row[col("selling_price")]) if col("selling_price") else 0.0
            cost_per_serving = _float_col(row[col("cost_per_serving")]) if col("cost_per_serving") else 0.0
            serving_size = _float_col(row[col("serving_size")], default=200.0) if col("serving_size") else 200.0

            item = MenuItem(
                menu_id=menu.id,
                dish_name=dish_name,
                category=category,
                selling_price=selling_price,
                cost_per_serving=cost_per_serving,
                serving_size=serving_size,
            )
            db.add(item)
            db.flush()
            rows_imported += 1
        except Exception as exc:
            errors.append(f"Row {row_num}: {exc}")
            rows_skipped += 1

    db.flush()
    return rows_imported, rows_skipped, errors


def _normalize_daypart(raw) -> str:
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return "all_day"
    words = set(str(raw).strip().lower().replace("-", " ").replace("_", " ").split())
    if words & {"breakfast", "brunch", "morning", "am"}:
        return "breakfast"
    if words & {"lunch", "noon", "midday"}:
        return "lunch"
    if words & {"dinner", "evening", "supper", "pm"}:
        return "dinner"
    if words & {"late", "night", "overnight"}:
        return "late_night"
    return "all_day"


def _import_item_sales(df, mapping, org_id, loc_id, db, import_job_id) -> tuple:
    from sqlalchemy import func as sa_func
    from app.models.db_models import ItemSale

    def col(name):
        raw = mapping.get(name)
        return raw if raw and raw in df.columns else None

    allowed_locations = {l.id for l in db.query(Location).filter(Location.organization_id == org_id).all()}
    imported = skipped = 0
    errors: List[str] = []
    # Order-level reports (Petpooja, Square, Toast exports) have one row per order line: add them up per
    # location / date / daypart / item / channel first, so the same dish on several orders is counted, not skipped.
    totals: Dict[tuple, dict] = {}
    for idx, row in df.iterrows():
        row_num = idx + 2
        try:
            sale_date = parse_day(row[col("date")])
            name = str(row[col("menu_item")]).strip()
            if not name or name.lower() in ("nan", "none"):
                errors.append(f"Row {row_num}: menu item is empty")
                skipped += 1
                continue
            qty = float(row[col("quantity")])
            if qty < 0:
                errors.append(f"Row {row_num}: quantity cannot be negative ({qty})")
                skipped += 1
                continue
            daypart = _normalize_daypart(row[col("daypart")]) if col("daypart") else "all_day"
            revenue = _float_col(row[col("revenue")], default=None) if col("revenue") else None
            channel = normalize_channel(row[col("channel")] if col("channel") else None,
                                        row[col("order_source")] if col("order_source") else None)
            row_loc = loc_id
            if col("location_id") and not pd.isna(row[col("location_id")]):
                row_loc = int(float(row[col("location_id")]))
                if row_loc not in allowed_locations:
                    errors.append(f"Row {row_num}: location {row_loc} does not belong to your organization")
                    skipped += 1
                    continue
            key = (row_loc, sale_date, daypart, name.lower(), channel)
            t = totals.setdefault(key, {"name": name, "qty": 0.0, "revenue": None, "rows": 0})
            t["qty"] += qty
            if revenue is not None:
                t["revenue"] = (t["revenue"] or 0.0) + revenue
            t["rows"] += 1
        except Exception as exc:
            errors.append(f"Row {row_num}: {exc}")
            skipped += 1
    for (row_loc, sale_date, daypart, _, channel), t in totals.items():
        # Already imported (an earlier upload of the same report): skip instead of double counting
        dup = db.query(ItemSale).filter(
            ItemSale.organization_id == org_id, ItemSale.location_id == row_loc,
            ItemSale.sale_date == sale_date, ItemSale.daypart == daypart, ItemSale.channel == channel,
            sa_func.lower(ItemSale.menu_item_name) == t["name"].lower(),
        ).first()
        if dup:
            skipped += t["rows"]
            continue
        db.add(ItemSale(
            organization_id=org_id, location_id=row_loc, sale_date=sale_date, daypart=daypart,
            menu_item_name=t["name"], channel=channel, quantity=round(t["qty"], 3),
            revenue=None if t["revenue"] is None else round(t["revenue"], 2), source="csv",
            import_job_id=import_job_id,
        ))
        imported += t["rows"]
    db.flush()
    return imported, skipped, errors


# ---------------------------------------------------------------------------
# Sample templates
# ---------------------------------------------------------------------------

TEMPLATES = {
    "item_sales": {
        "description": "Item-level sales (one row per item per day or daypart) — used for forecasting",
        "content": """date,menu_item,quantity,daypart,revenue
01-11-2026,Chicken Burger,118,lunch,1532.82
01-11-2026,Chicken Burger,64,dinner,831.36
01-11-2026,French Fries,176,lunch,878.24
01-11-2026,Veg Burger,41,lunch,491.59
02-11-2026,Chicken Burger,124,lunch,1610.76
02-11-2026,French Fries,181,lunch,903.19
""",
    },
    "sales": {
        "description": "Sales / meal log data",
        "content": """date,meal_type,actual_count,location_id,menu_item,is_holiday,has_event,weather
01-11-2026,lunch,142,1,Grilled Chicken Sandwich,FALSE,FALSE,clear
01-11-2026,dinner,98,1,BBQ Burger,FALSE,FALSE,clear
02-11-2026,breakfast,65,1,Avocado Toast,FALSE,FALSE,cloudy
02-11-2026,lunch,155,1,Caesar Salad,FALSE,FALSE,cloudy
03-11-2026,lunch,180,1,Fish Tacos,TRUE,FALSE,rainy
""",
    },
    "inventory": {
        "description": "Ingredient inventory",
        "content": """name,unit,current_stock,reorder_level,avg_daily_usage,unit_cost,supplier
Chicken Breast,lbs,120.0,40.0,20.0,3.50,US Foods
Ground Beef,lbs,80.0,30.0,15.0,4.20,Sysco
Romaine Lettuce,lbs,25.0,10.0,5.0,1.80,Local Farms
Burger Buns,pcs,200.0,80.0,40.0,0.35,Bakehouse
Canola Oil,gal,8.0,3.0,1.0,12.00,US Foods
Cheddar Cheese,lbs,30.0,10.0,6.0,5.50,Sysco
""",
    },
    "menu": {
        "description": "Menu items",
        "content": """dish_name,category,selling_price,cost_per_serving,serving_size
Grilled Chicken Sandwich,main,12.99,3.50,8
BBQ Burger,main,13.99,4.20,10
Avocado Toast,main,9.99,2.10,6
Caesar Salad,side,8.99,1.80,5
French Fries,side,4.99,0.90,4
Fish Tacos,main,14.99,4.80,10
Cheese Quesadilla,main,10.99,2.50,8
Lemonade,beverage,3.49,0.50,12
""",
    },
}


TEMPLATES.update({
    "item_sales_in": {
        "description": "Item-level sales for an Indian restaurant (rupees)",
        "content": """date,menu_item,quantity,daypart,revenue
01-11-2026,Chicken Biryani,64,lunch,17920
01-11-2026,Chicken Biryani,41,dinner,11480
01-11-2026,Masala Dosa,52,lunch,6240
01-11-2026,Paneer Butter Masala,33,dinner,9240
01-11-2026,Butter Naan,88,dinner,5280
02-11-2026,Masala Chai,120,all_day,3600
""",
    },
    "inventory_in": {
        "description": "Ingredient inventory for an Indian restaurant (kg, litres, rupees)",
        "content": """name,unit,current_stock,reorder_level,avg_daily_usage,unit_cost,supplier
Basmati Rice,kg,80,30,12,110,Local Wholesaler
Cooking Oil,l,40,15,6,150,Local Wholesaler
Onion,kg,60,25,10,35,Mandi Vendor
Paneer,kg,15,6,3,340,Dairy Supplier
Milk,l,50,20,12,56,Dairy Supplier
""",
    },
    "menu_in": {
        "description": "Menu items for an Indian restaurant (rupees)",
        "content": """dish_name,category,selling_price,cost_per_serving,serving_size
Chicken Biryani,main,280,95,350
Paneer Butter Masala,main,280,90,250
Masala Dosa,main,120,35,200
Butter Naan,starch,60,14,100
Masala Chai,beverage,30,9,150
""",
    },
})


@router.get("/templates")
def list_templates():
    """List available sample template downloads."""
    return [
        {"name": name, "description": info["description"], "download_url": f"/importer/templates/{name}"}
        for name, info in TEMPLATES.items()
    ]


@router.get("/templates/{name}")
def download_template(name: str):
    """Download a sample CSV template."""
    if name not in TEMPLATES:
        raise HTTPException(status_code=404, detail=f"Template '{name}' not found. Available: {', '.join(TEMPLATES.keys())}")

    content = TEMPLATES[name]["content"]
    return Response(
        content=content.encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=foodsavo_{name}_template.csv"},
    )
