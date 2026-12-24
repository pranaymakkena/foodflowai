"""
Forecast quality endpoints.

  GET    /forecast/closures?location_id=         store closures (past and planned)
  POST   /forecast/closures                       add a closure (owner, admin, manager)
  DELETE /forecast/closures/{id}
  POST   /forecast/feedback                       a manager's verdict on one dish's forecast for one day
  GET    /forecast/feedback?location_id=&days=    recent feedback with a per-dish summary
  GET    /forecast/drift?location_id=             recent accuracy vs the model's backtest (see app.ml.forecast_quality)
"""
import json
from collections import Counter, defaultdict
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.access import get_location_or_404
from app.database import get_db
from app.middleware import CurrentUser, RoleRequired
from app.ml.forecast_quality import DRIFT_DAYS, drift_assessment
from app.models.db_models import ForecastFeedback, ForecastRun, ItemForecast, ItemSale, StoreClosure, User
from app.us_calendar import local_today

router = APIRouter(prefix="/forecast", tags=["forecast quality"])

VERDICTS = ("too_high", "too_low", "about_right")
FEEDBACK_REASONS = ("event", "weather", "promo", "staffing", "stockout", "menu_change", "other")


# ---------------------------------------------------------------------------
# Drift (shared with the Today page and the scheduler)
# ---------------------------------------------------------------------------

def location_drift(db: Session, org_id: int, location_id: int, today: date) -> dict:
    since = today - timedelta(days=DRIFT_DAYS)
    fc = db.query(ItemForecast.forecast_date, ItemForecast.menu_item_name, ItemForecast.predicted_qty).filter(
        ItemForecast.organization_id == org_id, ItemForecast.location_id == location_id, ItemForecast.channel == "ALL",
        ItemForecast.forecast_date >= since, ItemForecast.forecast_date < today).all()
    actual = {}
    for d, n, q in db.query(ItemSale.sale_date, ItemSale.menu_item_name, func.sum(ItemSale.quantity)).filter(
            ItemSale.organization_id == org_id, ItemSale.location_id == location_id,
            ItemSale.sale_date >= since, ItemSale.sale_date < today,
    ).group_by(ItemSale.sale_date, ItemSale.menu_item_name).all():
        actual[(d, (n or "").strip().lower())] = float(q or 0)
    by_day = defaultdict(list)
    for d, n, p in fc:
        by_day[d].append(((n or "").strip().lower(), float(p or 0)))
    a_list, p_list, days = [], [], 0
    for d, rows in by_day.items():
        covered = sum(1 for k, _ in rows if (d, k) in actual)
        if covered < 0.5 * len(rows):          # incomplete sales upload: not a forecast error
            continue
        days += 1
        for k, p in rows:
            a_list.append(actual.get((d, k), 0.0))
            p_list.append(p)
    run = db.query(ForecastRun).filter(ForecastRun.organization_id == org_id, ForecastRun.location_id == location_id) \
        .order_by(ForecastRun.version.desc()).first()
    ref = None
    if run and run.metrics:
        try:
            bt = json.loads(run.metrics).get("backtest") or {}
            ref = (bt.get(run.method_selected) or bt.get("seasonal_naive") or {}).get("wape")
        except (TypeError, ValueError):
            ref = None
    out = drift_assessment(a_list, p_list, days, ref)
    out["latest_run"] = None if not run else {"version": run.version, "created_at": run.created_at,
                                               "method": run.method_selected}
    return out


@router.get("/analog-suggestions")
def analog_suggestions(location_id: int, current_user: User = Depends(CurrentUser()), db: Session = Depends(get_db)):
    """Other stores ranked as analogs for a new store (app.analogs.similar_stores)."""
    from app.analogs import similar_stores
    loc = get_location_or_404(db, current_user, location_id)
    return {"location_id": loc.id, "suggestions": similar_stores(db, current_user.organization_id, loc.id)}


@router.get("/drift")
def drift(location_id: int, current_user: User = Depends(CurrentUser()), db: Session = Depends(get_db)):
    loc = get_location_or_404(db, current_user, location_id)
    return {"location_id": loc.id, **location_drift(db, current_user.organization_id, loc.id, local_today(loc.timezone))}


# ---------------------------------------------------------------------------
# Closures
# ---------------------------------------------------------------------------

class ClosureIn(BaseModel):
    location_id: int
    start_date: date
    end_date: Optional[date] = None
    reason: Optional[str] = Field(None, max_length=120)


def _closure_out(c: StoreClosure) -> dict:
    return {"id": c.id, "location_id": c.location_id, "start_date": c.start_date.isoformat(),
            "end_date": c.end_date.isoformat(), "reason": c.reason,
            "days": (c.end_date - c.start_date).days + 1}


@router.get("/closures")
def list_closures(location_id: int, current_user: User = Depends(CurrentUser()), db: Session = Depends(get_db)):
    loc = get_location_or_404(db, current_user, location_id)
    rows = db.query(StoreClosure).filter(StoreClosure.organization_id == current_user.organization_id,
                                         StoreClosure.location_id == loc.id).order_by(StoreClosure.start_date.desc()).all()
    return [_closure_out(c) for c in rows]


@router.post("/closures")
def add_closure(req: ClosureIn, current_user: User = Depends(RoleRequired("owner", "admin", "manager")),
                db: Session = Depends(get_db)):
    loc = get_location_or_404(db, current_user, req.location_id)
    end = req.end_date or req.start_date
    if end < req.start_date:
        raise HTTPException(status_code=400, detail="The end date is before the start date.")
    if (end - req.start_date).days > 365:
        raise HTTPException(status_code=400, detail="A closure can be at most a year long.")
    c = StoreClosure(organization_id=current_user.organization_id, location_id=loc.id, start_date=req.start_date,
                     end_date=end, reason=(req.reason or "").strip() or None, created_by_user_id=current_user.id)
    db.add(c)
    db.commit()
    db.refresh(c)
    return {**_closure_out(c), "note": "Update the forecast so prep and buying reflect the closure."}


@router.delete("/closures/{closure_id}")
def delete_closure(closure_id: int, current_user: User = Depends(RoleRequired("owner", "admin", "manager")),
                   db: Session = Depends(get_db)):
    c = db.query(StoreClosure).filter(StoreClosure.id == closure_id,
                                      StoreClosure.organization_id == current_user.organization_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Closure not found")
    get_location_or_404(db, current_user, c.location_id)
    db.delete(c)
    db.commit()
    return {"deleted": closure_id}


# ---------------------------------------------------------------------------
# Manager feedback
# ---------------------------------------------------------------------------

class FeedbackIn(BaseModel):
    location_id: int
    forecast_date: date
    menu_item_name: str = Field(min_length=1, max_length=200)
    verdict: str
    reason: Optional[str] = None
    note: Optional[str] = Field(None, max_length=500)

    @field_validator("verdict")
    @classmethod
    def _v(cls, v):
        if v not in VERDICTS:
            raise ValueError(f"verdict must be one of {list(VERDICTS)}")
        return v

    @field_validator("reason")
    @classmethod
    def _r(cls, v):
        if v is not None and v not in FEEDBACK_REASONS:
            raise ValueError(f"reason must be one of {list(FEEDBACK_REASONS)}")
        return v


def feedback_summary(db: Session, org_id: int, location_id: int, since: date) -> dict:
    """Per dish (lower case): counts of each verdict since `since`."""
    out = defaultdict(Counter)
    for name, v in db.query(ForecastFeedback.menu_item_name, ForecastFeedback.verdict).filter(
            ForecastFeedback.organization_id == org_id, ForecastFeedback.location_id == location_id,
            ForecastFeedback.forecast_date >= since).all():
        out[(name or "").strip().lower()][v] += 1
    return {k: dict(v) for k, v in out.items()}


@router.post("/feedback")
def add_feedback(req: FeedbackIn, current_user: User = Depends(RoleRequired("owner", "admin", "manager", "kitchen_staff")),
                 db: Session = Depends(get_db)):
    loc = get_location_or_404(db, current_user, req.location_id)
    fc = db.query(ItemForecast).filter(ItemForecast.organization_id == current_user.organization_id,
                                       ItemForecast.location_id == loc.id, ItemForecast.forecast_date == req.forecast_date,
                                       ItemForecast.channel == "ALL",
                                       func.lower(ItemForecast.menu_item_name) == req.menu_item_name.strip().lower()).first()
    # One verdict per person, dish and day: a second tap changes it
    prev = db.query(ForecastFeedback).filter(
        ForecastFeedback.organization_id == current_user.organization_id, ForecastFeedback.location_id == loc.id,
        ForecastFeedback.forecast_date == req.forecast_date, ForecastFeedback.user_id == current_user.id,
        func.lower(ForecastFeedback.menu_item_name) == req.menu_item_name.strip().lower()).first()
    row = prev or ForecastFeedback(organization_id=current_user.organization_id, location_id=loc.id,
                                   forecast_date=req.forecast_date, menu_item_name=req.menu_item_name.strip(),
                                   user_id=current_user.id)
    row.verdict, row.reason, row.note = req.verdict, req.reason, (req.note or "").strip() or None
    row.forecast_qty = fc.predicted_qty if fc else None
    if not prev:
        db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "forecast_date": row.forecast_date.isoformat(), "menu_item_name": row.menu_item_name,
            "verdict": row.verdict, "reason": row.reason, "note": row.note, "forecast_qty": row.forecast_qty,
            "updated": bool(prev)}


@router.get("/feedback")
def list_feedback(location_id: int, days: int = Query(28, ge=1, le=365),
                  current_user: User = Depends(CurrentUser()), db: Session = Depends(get_db)):
    loc = get_location_or_404(db, current_user, location_id)
    since = local_today(loc.timezone) - timedelta(days=days)
    rows = db.query(ForecastFeedback).filter(
        ForecastFeedback.organization_id == current_user.organization_id, ForecastFeedback.location_id == loc.id,
        ForecastFeedback.forecast_date >= since).order_by(ForecastFeedback.forecast_date.desc()).limit(500).all()
    return {"location_id": loc.id, "summary": feedback_summary(db, current_user.organization_id, loc.id, since),
            "entries": [{"id": r.id, "forecast_date": r.forecast_date.isoformat(), "menu_item_name": r.menu_item_name,
                         "verdict": r.verdict, "reason": r.reason, "note": r.note, "forecast_qty": r.forecast_qty}
                        for r in rows]}
