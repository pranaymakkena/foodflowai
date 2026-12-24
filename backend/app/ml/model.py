import pickle
import io
import os
import numpy as np
import pandas as pd
from xgboost import XGBRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error

from app.ml.features import build_features, FEATURE_COLS, WEATHER_MAP, MEAL_MAP, MEAL_DEFAULTS
from app.config import settings


# ---------------------------------------------------------------------------
# Model persistence helpers — Neon Object Storage (primary) + local disk (fallback)
# ---------------------------------------------------------------------------

def _model_key(org_id: int) -> str:
    """Storage key for a per-org model bundle."""
    return f"models/org-{org_id}/ml_model.pkl"


def _save_model_bundle(bundle: dict, org_id: int) -> None:
    """Persist model bundle to Neon Object Storage and local disk."""
    data = pickle.dumps(bundle)
    # Try Neon Object Storage first (survives container restarts)
    try:
        from app import storage as neon_storage
        neon_storage.upload_file(_model_key(org_id), data, content_type="application/octet-stream")
    except Exception as e:
        import logging
        logging.getLogger("uvicorn.error").warning(f"[ML] Could not save model to Neon Storage: {e}")

    # Always write local fallback (fast access within the same container lifetime)
    local_path = f"{settings.MODEL_PATH}.org{org_id}"
    try:
        with open(local_path, "wb") as f:
            f.write(data)
    except Exception:
        pass  # local disk write failure is non-fatal


def _load_model_bundle(org_id: int) -> dict | None:
    """Load model bundle from Neon Object Storage or local disk fallback."""
    # Try Neon Object Storage
    try:
        from app import storage as neon_storage
        data = neon_storage.download_file(_model_key(org_id))
        if data:
            bundle = pickle.loads(data)
            if not isinstance(bundle, dict):
                bundle = {"model": bundle, "mae": 30.0, "n_rows": 0, "is_synthetic": True}
            return bundle
    except Exception:
        pass

    # Try local disk fallback
    local_path = f"{settings.MODEL_PATH}.org{org_id}"
    if os.path.exists(local_path):
        with open(local_path, "rb") as f:
            bundle = pickle.load(f)
        if not isinstance(bundle, dict):
            bundle = {"model": bundle, "mae": 30.0, "n_rows": 0, "is_synthetic": True}
        return bundle

    return None


def _save_legacy_model(bundle: dict) -> None:
    """Save the shared / legacy model (used for synthetic bootstrap)."""
    data = pickle.dumps(bundle)
    try:
        from app import storage as neon_storage
        neon_storage.upload_file("models/shared/ml_model.pkl", data, content_type="application/octet-stream")
    except Exception:
        pass
    try:
        with open(settings.MODEL_PATH, "wb") as f:
            f.write(data)
    except Exception:
        pass


def train_model(df: pd.DataFrame, org_id: int = 0):
    """Train XGBoost model on a meal-log DataFrame and save per-org to Neon Object Storage."""
    df = df.sort_values("date").reset_index(drop=True)

    df["lag_1"] = df["actual_count"].shift(1).fillna(df["actual_count"].mean())
    df["lag_7"] = df["actual_count"].shift(7).fillna(df["actual_count"].mean())
    df["rolling_7_mean"] = df["actual_count"].rolling(7, min_periods=1).mean()

    df["meal_type_enc"] = df["meal_type"].map(MEAL_MAP).fillna(1)
    df["weather_enc"] = df["weather"].map(WEATHER_MAP).fillna(0)
    df["is_weekend"] = df["day_of_week"].apply(lambda x: int(x >= 5))
    df["month"] = pd.to_datetime(df["date"]).dt.month
    df["week_of_year"] = pd.to_datetime(df["date"]).dt.isocalendar().week.astype(int)

    col_map = {
        "day_of_week": "day_of_week",
        "month": "month",
        "week_of_year": "week_of_year",
        "is_weekend": "is_weekend",
        "meal_type": "meal_type_enc",
        "is_holiday": "is_holiday",
        "has_event": "has_event",
        "weather": "weather_enc",
        "lag_1": "lag_1",
        "lag_7": "lag_7",
        "rolling_7_mean": "rolling_7_mean",
    }

    X = df[[v for v in col_map.values()]].copy()
    X.columns = FEATURE_COLS
    y = df["actual_count"]

    # Only split if we have enough data
    if len(X) >= 20:
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, shuffle=False
        )
    else:
        X_train, X_test, y_train, y_test = X, X, y, y

    model = XGBRegressor(
        n_estimators=300,
        max_depth=6,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=3,
        random_state=42,
    )
    model.fit(X_train, y_train)

    preds = model.predict(X_test)
    mae = mean_absolute_error(y_test, preds)

    # Store MAE alongside the model so predict() can use it for confidence
    bundle = {"model": model, "mae": mae, "n_rows": len(X), "is_synthetic": False}
    print(f"[ML] Training complete. MAE = {mae:.1f} diners on {len(X)} rows for org {org_id}")

    _save_model_bundle(bundle, org_id)
    return model, mae


def _bootstrap_synthetic_model():
    """
    Train a baseline model on synthetic data so the app always has
    a real model from day one.  Marked is_synthetic=True so confidence
    is capped lower to signal that real data will improve it.
    """
    from app.ml.generate_data import generate_sample_data
    print("[ML] No model found — bootstrapping from synthetic data…")
    df = generate_sample_data(days=365)
    df = df.sort_values("date").reset_index(drop=True)

    df["lag_1"] = df["actual_count"].shift(1).fillna(df["actual_count"].mean())
    df["lag_7"] = df["actual_count"].shift(7).fillna(df["actual_count"].mean())
    df["rolling_7_mean"] = df["actual_count"].rolling(7, min_periods=1).mean()
    df["meal_type_enc"] = df["meal_type"].map(MEAL_MAP).fillna(1)
    df["weather_enc"] = df["weather"].map(WEATHER_MAP).fillna(0)
    df["is_weekend"] = df["day_of_week"].apply(lambda x: int(x >= 5))
    df["month"] = pd.to_datetime(df["date"]).dt.month
    df["week_of_year"] = pd.to_datetime(df["date"]).dt.isocalendar().week.astype(int)

    cols = ["day_of_week", "month", "week_of_year", "is_weekend",
            "meal_type_enc", "is_holiday", "has_event", "weather_enc",
            "lag_1", "lag_7", "rolling_7_mean"]
    X = df[cols].copy()
    X.columns = FEATURE_COLS
    y = df["actual_count"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, shuffle=False
    )
    model = XGBRegressor(
        n_estimators=200, max_depth=5, learning_rate=0.08,
        subsample=0.8, colsample_bytree=0.8, random_state=42,
    )
    model.fit(X_train, y_train)
    mae = mean_absolute_error(y_test, model.predict(X_test))

    bundle = {"model": model, "mae": mae, "n_rows": len(X), "is_synthetic": True}
    print(f"[ML] Synthetic bootstrap complete. MAE = {mae:.1f} on {len(X)} rows")

    _save_legacy_model(bundle)
    return bundle


def load_model(org_id: int = 0):
    """Load model bundle for a specific org, falling back to synthetic baseline."""
    # Try per-org model first
    if org_id:
        bundle = _load_model_bundle(org_id)
        if bundle:
            return bundle

    # Try shared/legacy local model
    if os.path.exists(settings.MODEL_PATH):
        with open(settings.MODEL_PATH, "rb") as f:
            bundle = pickle.load(f)
        if not isinstance(bundle, dict):
            bundle = {"model": bundle, "mae": 30.0, "n_rows": 0, "is_synthetic": True}
        return bundle

    # No model at all — build one from synthetic data
    return _bootstrap_synthetic_model()


def _confidence_from_mae(mae: float, predicted: float, is_synthetic: bool) -> float:
    """
    Convert MAE into a 0–1 confidence score.

    Logic: confidence = 1 - (mae / predicted)
    A MAE of 10 on a prediction of 200 → 95% confidence.
    A MAE of 60 on a prediction of 200 → 70% confidence.

    Synthetic-only models are capped at 0.72 to signal they need real data.
    Real-data models are capped at 0.96.
    """
    if predicted <= 0:
        return 0.60
    raw = 1.0 - (mae / max(predicted, 1))
    raw = max(0.40, min(raw, 1.0))
    cap = 0.72 if is_synthetic else 0.96
    return round(min(raw, cap), 2)


def predict(features: dict, org_id: int = 0) -> tuple:
    """Return (predicted_count, confidence_score, model_source)."""
    bundle = load_model(org_id)
    model = bundle["model"]
    mae = bundle["mae"]
    is_synthetic = bundle.get("is_synthetic", True)

    X = pd.DataFrame([features])[FEATURE_COLS]
    raw = float(model.predict(X)[0])
    count = max(30, int(round(raw)))

    confidence = _confidence_from_mae(mae, raw, is_synthetic)
    source = "synthetic" if is_synthetic else "real"
    return count, confidence, source


def count_to_quantities(count: int, meal_type: str) -> dict:
    """Convert headcount → US food-prep quantities (all in lbs).

    Categories (US):
      main   – main / entree (protein dish)
      side   – sides / vegetables
      starch – bread / starches
    """
    if meal_type == "breakfast":
        return {
            "main_lbs": round(count * 0.35, 1),
            "side_lbs": round(count * 0.15, 1),
            "starch_lbs": round(count * 0.25, 1),
        }
    elif meal_type == "lunch":
        return {
            "main_lbs": round(count * 0.55, 1),
            "side_lbs": round(count * 0.26, 1),
            "starch_lbs": round(count * 0.15, 1),
        }
    else:  # dinner
        return {
            "main_lbs": round(count * 0.60, 1),
            "side_lbs": round(count * 0.30, 1),
            "starch_lbs": round(count * 0.20, 1),
        }
