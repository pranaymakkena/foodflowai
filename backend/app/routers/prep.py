"""
Daily kitchen prep plan built from item forecasts and recipes.

  POST  /prep/plan/generate   create checklist for a date from stored forecasts
  GET   /prep/plan            checklist + ingredient requirements for a date
  PATCH /prep/tasks/{id}      mark done, record actual prepared, shortages, excess
  GET   /prep/requirements    ingredient requirements over a date range
"""
import json
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware import CurrentUser, RoleRequired
from app.demand_adjust import build_prep_plan, effective_servings
from app.models.db_models import PrepTask, User
from app.prep_rules import labor_summary
from app.requirements_calc import ingredient_requirements
from app.access import get_location_or_404, require_feature
from app.us_calendar import local_today

router = APIRouter(prefix="/prep", tags=["prep"])

PREP_STATUSES = {"pending", "done", "skipped"}


def _forecast_servings(db, org_id, location_id, start: date, end: date):
    """(date, item, servings) from stored forecasts, with active overrides and intraday nowcasts applied."""
    return effective_servings(db, org_id, location_id, start, end)


def _top_ups(db, org_id: int, location_id: int, d: date, tasks) -> dict:
    """
    Task id -> extra servings to make, for tasks already done when the forecast has since gone up (an override, a
    spike, a new forecast). Rounded up to whole batches. Only done tasks: pending tasks are rebuilt instead.
    """
    from app.demand_adjust import effective_forecasts
    from app.prep_rules import plan_batches
    from app.requirements_calc import menu_items_for_location
    done = [t for t in tasks if t.status == "done"]
    if not done:
        return {}
    now = {e["menu_item_name"].strip().lower(): e["predicted_qty"] for e in effective_forecasts(db, org_id, location_id, d, d)}
    menu = menu_items_for_location(db, org_id, location_id)
    out = {}
    for t in done:
        key = t.menu_item_name.strip().lower()
        if key not in now:
            continue
        made = t.actual_prepared_qty if t.actual_prepared_qty is not None else t.planned_qty
        gap = now[key] - (t.carry_over_qty or 0.0) - (made or 0.0)
        if gap > 0.5:
            mi = menu.get(key)
            _, extra = plan_batches(gap, mi.batch_size if mi else 1.0, 1.0)
            out[t.id] = extra
    return out


def _task_out(t: PrepTask) -> dict:
    return {
        "id": t.id, "prep_date": t.prep_date.isoformat(), "menu_item_name": t.menu_item_name,
        "planned_qty": t.planned_qty, "forecast_qty": t.forecast_qty,
        "actual_prepared_qty": t.actual_prepared_qty, "status": t.status,
        "shortage_qty": t.shortage_qty, "excess_qty": t.excess_qty, "notes": t.notes,
        "completed_at": t.completed_at,
        # How the quantity was reached: forecast - carry-over = need, rounded up to whole batches
        "need_qty": t.need_qty, "carry_over_qty": t.carry_over_qty or 0.0, "carry_over_note": t.carry_over_note,
        "batch_size": t.batch_size or 1.0, "batches": t.batches,
        "covered_by_carry_over": (t.planned_qty or 0) <= 0,
        "prep_minutes": t.prep_minutes or 0.0,
        "labor_by_daypart": json.loads(t.labor_by_daypart) if t.labor_by_daypart else {},
        "data_sufficiency": t.data_sufficiency,
        "low_confidence": t.data_sufficiency in ("limited", "insufficient"),
        "buffer_pct": t.buffer_pct or 0.0,
        "adjusted_from_qty": t.adjusted_from_qty, "adjust_reason": t.adjust_reason,
        "sold_out": bool(t.sold_out),
    }


class GeneratePlanRequest(BaseModel):
    location_id: int
    prep_date: Optional[date] = None   # defaults to today in the location's time zone


@router.post("/plan/generate")
def generate_plan(
    req: GeneratePlanRequest,
    current_user: User = Depends(RoleRequired("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    loc = get_location_or_404(db, current_user, req.location_id)
    d = req.prep_date or local_today(loc.timezone)
    # Untouched tasks are rebuilt from the effective forecast; tasks staff already worked on are kept
    result = build_prep_plan(db, current_user.organization_id, loc.id, d)
    if result is None:
        raise HTTPException(
            status_code=409,
            detail=f"No forecast exists for {d.isoformat()}. Generate a demand forecast first.",
        )
    db.commit()
    return result


@router.get("/plan")
def get_plan(
    location_id: int,
    prep_date: Optional[date] = None,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    loc = get_location_or_404(db, current_user, location_id)
    d = prep_date or local_today(loc.timezone)
    tasks = db.query(PrepTask).filter(
        PrepTask.organization_id == current_user.organization_id,
        PrepTask.location_id == loc.id,
        PrepTask.prep_date == d,
    ).order_by(PrepTask.menu_item_name).all()
    servings = [(d, t.menu_item_name, t.planned_qty) for t in tasks if t.status != "skipped"]
    reqs = ingredient_requirements(db, current_user.organization_id, loc.id, servings)
    top_ups = _top_ups(db, current_user.organization_id, loc.id, d, tasks)
    # Items fully covered by carry-over have nothing to make, so they do not count toward progress
    active = [t for t in tasks if (t.planned_qty or 0) > 0]
    done = sum(1 for t in active if t.status == "done")
    return {
        "location_id": loc.id, "location_name": loc.name, "prep_date": d.isoformat(),
        "progress": {"done": done, "total": len(active)},
        "labor": labor_summary(tasks),
        "tasks": [{**_task_out(t), "top_up_qty": top_ups.get(t.id)} for t in tasks],
        "requirements": reqs,
    }


class TaskUpdate(BaseModel):
    status: Optional[str] = None
    actual_prepared_qty: Optional[float] = Field(default=None, ge=0)
    shortage_qty: Optional[float] = Field(default=None, ge=0)
    excess_qty: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = Field(default=None, max_length=1000)
    # The chef's own number to make (servings), and why; the plan's number is kept in adjusted_from_qty
    planned_qty: Optional[float] = Field(default=None, ge=0, le=100000)
    adjust_reason: Optional[str] = Field(default=None, max_length=200)
    sold_out: Optional[bool] = None


@router.patch("/tasks/{task_id}")
def update_task(
    task_id: int,
    req: TaskUpdate,
    current_user: User = Depends(RoleRequired("owner", "admin", "manager", "kitchen_staff")),
    db: Session = Depends(get_db),
):
    t = db.query(PrepTask).filter(
        PrepTask.id == task_id, PrepTask.organization_id == current_user.organization_id,
    ).first()
    if not t:
        raise HTTPException(status_code=404, detail="Prep task not found")
    get_location_or_404(db, current_user, t.location_id)     # staff limited to some stores can't edit others
    data = req.model_dump(exclude_none=True)
    if "status" in data and data["status"] not in PREP_STATUSES:
        raise HTTPException(status_code=400, detail=f"status must be one of {sorted(PREP_STATUSES)}")
    new_qty = data.pop("planned_qty", None)
    reason = data.pop("adjust_reason", None)
    if new_qty is not None and abs(new_qty - (t.planned_qty or 0)) > 1e-9:
        original = t.adjusted_from_qty if t.adjusted_from_qty is not None else t.planned_qty
        t.planned_qty = float(new_qty)
        if abs(new_qty - (original or 0)) < 1e-9:          # set back to the plan's number: no longer a change
            t.adjusted_from_qty, t.adjust_reason = None, None
        else:
            t.adjusted_from_qty, t.adjust_reason = original, (reason or "").strip() or None
    elif reason is not None and t.adjusted_from_qty is not None:
        t.adjust_reason = reason.strip() or None
    for k, v in data.items():
        setattr(t, k, v)
    if data.get("status") == "done":
        t.completed_by_user_id = current_user.id
        t.completed_at = datetime.utcnow()
        if t.actual_prepared_qty is None:
            t.actual_prepared_qty = t.planned_qty
    db.commit()
    db.refresh(t)
    return _task_out(t)


@router.get("/requirements")
def get_requirements(
    location_id: int,
    start: Optional[date] = None,
    days: int = 1,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    loc = get_location_or_404(db, current_user, location_id)
    s = start or (local_today(loc.timezone) + timedelta(days=1))
    e = s + timedelta(days=min(max(days, 1), 30) - 1)
    servings = _forecast_servings(db, current_user.organization_id, loc.id, s, e)
    result = ingredient_requirements(db, current_user.organization_id, loc.id, servings)
    result.update({"start": s.isoformat(), "end": e.isoformat(), "forecast_rows": len(servings)})
    return result
