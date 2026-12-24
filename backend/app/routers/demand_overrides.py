"""
Promo / viral-spike overrides and intraday velocity nowcasting.

  POST /forecast/overrides                    create an override (and rebuild today's prep list if it covers today)
  GET  /forecast/overrides                    list overrides (optionally only active / for a location or date)
  POST /forecast/overrides/{id}/deactivate    switch an override off (and rebuild today's prep list)
  POST /forecast/nowcast/{location_id}        compare today's sales so far with the expected pace; scale the rest of
                                              today and update the prep list when an item is spiking
  GET  /forecast/velocity-alerts              intraday spike alerts for a location and date

Overrides never change the stored model forecast; they are applied when forecasts are read
(see app.demand_adjust.effective_forecasts).
"""
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import demand_adjust as da
from app.access import accessible_location_ids, get_location_or_404, require_feature
from app.database import get_db
from app.middleware import CurrentUser, RoleRequired
from app.models.db_models import (
    AuditLog, DemandOverride, IntradayVelocityAlert, Location, Menu, MenuItem, OverrideType, User,
)
from app.us_calendar import local_today

router = APIRouter(prefix="/forecast", tags=["forecast"])

DAYPARTS = {"breakfast", "lunch", "dinner", "late_night", "all_day"}
MAX_OVERRIDE_DAYS = 92
MANAGE_ROLES = ("owner", "admin", "manager")


# ---------------------------------------------------------------------------
# Overrides
# ---------------------------------------------------------------------------

class OverrideIn(BaseModel):
    location_id: Optional[int] = None              # empty = every location (owners/admins only)
    menu_item_id: Optional[int] = None
    menu_item_name: Optional[str] = Field(default=None, max_length=200)
    daypart: Optional[str] = None                  # empty = whole day
    start_date: date
    end_date: date
    override_type: OverrideType
    multiplier: float = Field(default=1.0, ge=0.1, le=10.0)
    additive_units: int = Field(default=0, ge=-10000, le=10000)
    # PROMO only: price discount as a fraction (0.2 = 20% off). With multiplier 1 and no unit boost the model
    # estimates the lift itself and lowers same-group items (substitution-group cannibalization).
    discount_pct: Optional[float] = Field(default=None, gt=0, le=0.9)
    label: Optional[str] = Field(default=None, max_length=60)
    notes: Optional[str] = Field(default=None, max_length=500)
    recalculate_prep: bool = True

    @field_validator("daypart")
    @classmethod
    def _daypart(cls, v):
        if v is None or not str(v).strip():
            return None
        v = str(v).strip().lower()
        if v not in DAYPARTS:
            raise ValueError(f"daypart must be one of {sorted(DAYPARTS)}")
        return v

    @model_validator(mode="after")
    def _check(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        if (self.end_date - self.start_date).days + 1 > MAX_OVERRIDE_DAYS:
            raise ValueError(f"An override can cover at most {MAX_OVERRIDE_DAYS} days")
        if self.discount_pct is not None and self.override_type != OverrideType.PROMO:
            raise ValueError("discount_pct only applies to PROMO overrides")
        if abs(self.multiplier - 1.0) < 1e-9 and self.additive_units == 0 and not self.discount_pct:
            raise ValueError("Set a multiplier other than 1, a unit boost or a promo discount; this override would change nothing")
        if not self.menu_item_id and not (self.menu_item_name or "").strip():
            raise ValueError("Choose a menu item")
        return self


def _override_out(o: DemandOverride, loc_names: Optional[dict] = None) -> dict:
    return {
        "id": o.id, "location_id": o.location_id,
        "location_name": (loc_names or {}).get(o.location_id) if o.location_id else "All locations",
        "menu_item_id": o.menu_item_id, "menu_item_name": o.menu_item_name, "daypart": o.daypart,
        "start_date": o.start_date.isoformat(), "end_date": o.end_date.isoformat(),
        "override_type": da.override_type_value(o), "multiplier": o.multiplier, "additive_units": o.additive_units,
        "discount_pct": o.discount_pct, "label": o.label, "notes": o.notes, "tag": da.override_tag(o), "is_active": bool(o.is_active),
        "created_by": o.created_by, "created_at": o.created_at,
        "deactivated_at": o.deactivated_at, "deactivated_by": o.deactivated_by,
    }


def _resolve_item(db: Session, org_id: int, location_id: Optional[int], req: OverrideIn):
    """Return (menu_item_id or None, item name). A given id must belong to the organization."""
    if req.menu_item_id:
        row = db.query(MenuItem, Menu).join(Menu, Menu.id == MenuItem.menu_id).filter(
            MenuItem.id == req.menu_item_id, Menu.organization_id == org_id).first()
        if not row:
            raise HTTPException(status_code=404, detail="Menu item not found")
        return row[0].id, row[0].dish_name.strip()
    name = req.menu_item_name.strip()
    q = db.query(MenuItem.id).join(Menu, Menu.id == MenuItem.menu_id).filter(
        Menu.organization_id == org_id, func.lower(MenuItem.dish_name) == name.lower())
    if location_id:
        q = q.filter(Menu.location_id == location_id)
    found = q.first()
    return (found[0] if found else None), name


def _target_locations(db: Session, user: User, o: DemandOverride) -> List[Location]:
    if o.location_id:
        loc = db.query(Location).filter(Location.id == o.location_id, Location.organization_id == user.organization_id).first()
        return [loc] if loc else []
    return db.query(Location).filter(Location.organization_id == user.organization_id).order_by(Location.id).all()


def _recalc_today(db: Session, user: User, o: DemandOverride) -> List[dict]:
    """Rebuild today's prep list at each location the override covers today."""
    out = []
    for loc in _target_locations(db, user, o):
        today = local_today(loc.timezone)
        if not (o.start_date <= today <= o.end_date):
            continue
        res = da.build_prep_plan(db, user.organization_id, loc.id, today)
        out.append({"location_id": loc.id, "location_name": loc.name, "prep_date": today.isoformat(),
                    "recalculated": res is not None,
                    **(res or {"reason": f"No forecast for {today.isoformat()} yet, so there is no prep list to update."})})
    return out


@router.post("/overrides")
def create_override(
    req: OverrideIn,
    current_user: User = Depends(RoleRequired(*MANAGE_ROLES)),
    _plan: User = Depends(require_feature("forecasting")),
    db: Session = Depends(get_db),
):
    org_id = current_user.organization_id
    if req.location_id:
        loc = get_location_or_404(db, current_user, req.location_id)
        earliest = local_today(loc.timezone)
    else:
        if current_user.role.value not in ("owner", "admin"):
            raise HTTPException(status_code=403, detail="Only owners and admins can create an override for all locations.")
        earliest = date.today() - timedelta(days=1)     # org-wide: lenient across time zones
    if req.end_date < earliest:
        raise HTTPException(status_code=400, detail="This override ends in the past.")
    item_id, name = _resolve_item(db, org_id, req.location_id, req)

    o = DemandOverride(
        organization_id=org_id, location_id=req.location_id, menu_item_id=item_id, menu_item_name=name,
        daypart=req.daypart, start_date=req.start_date, end_date=req.end_date, override_type=req.override_type,
        multiplier=req.multiplier, additive_units=req.additive_units, discount_pct=req.discount_pct,
        label=(req.label or "").strip() or None, notes=(req.notes or "").strip() or None,
        is_active=True, created_by=current_user.id,
    )
    db.add(o)
    db.flush()
    db.add(AuditLog(organization_id=org_id, user_id=current_user.id, action="create_demand_override",
                    entity_type="DemandOverride", entity_id=o.id, changes=da.override_tag(o) + f" · {name}"))
    prep = _recalc_today(db, current_user, o) if req.recalculate_prep else []
    db.commit()
    db.refresh(o)
    return {"override": _override_out(o), "prep": prep}


@router.get("/overrides")
def list_overrides(
    location_id: Optional[int] = None,
    active_only: bool = True,
    on_date: Optional[date] = None,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    org_id = current_user.organization_id
    q = db.query(DemandOverride).filter(DemandOverride.organization_id == org_id)
    if location_id:
        get_location_or_404(db, current_user, location_id)
        q = q.filter((DemandOverride.location_id == location_id) | DemandOverride.location_id.is_(None))
    else:
        allowed = accessible_location_ids(db, current_user)
        if allowed is not None:
            q = q.filter(DemandOverride.location_id.in_(allowed) | DemandOverride.location_id.is_(None))
    if active_only:
        q = q.filter(DemandOverride.is_active.is_(True))
    if on_date:
        q = q.filter(DemandOverride.start_date <= on_date, DemandOverride.end_date >= on_date)
    rows = q.order_by(DemandOverride.start_date.desc(), DemandOverride.id.desc()).limit(500).all()
    names = {l.id: l.name for l in db.query(Location).filter(Location.organization_id == org_id)}
    return [_override_out(o, names) for o in rows]


@router.post("/overrides/{override_id}/deactivate")
def deactivate_override(
    override_id: int,
    recalculate_prep: bool = True,
    current_user: User = Depends(RoleRequired(*MANAGE_ROLES)),
    db: Session = Depends(get_db),
):
    o = db.query(DemandOverride).filter(DemandOverride.id == override_id,
                                        DemandOverride.organization_id == current_user.organization_id).first()
    if not o:
        raise HTTPException(status_code=404, detail="Override not found")
    if o.location_id:
        get_location_or_404(db, current_user, o.location_id)
    elif current_user.role.value not in ("owner", "admin"):
        raise HTTPException(status_code=403, detail="Only owners and admins can change an override for all locations.")
    if not o.is_active:
        return {"override": _override_out(o), "prep": []}
    o.is_active = False
    o.deactivated_at = datetime.now(timezone.utc)
    o.deactivated_by = current_user.id
    db.add(AuditLog(organization_id=current_user.organization_id, user_id=current_user.id,
                    action="deactivate_demand_override", entity_type="DemandOverride", entity_id=o.id))
    db.flush()
    prep = _recalc_today(db, current_user, o) if recalculate_prep else []
    db.commit()
    db.refresh(o)
    return {"override": _override_out(o), "prep": prep}


# ---------------------------------------------------------------------------
# Intraday nowcast
# ---------------------------------------------------------------------------

class SoldSoFar(BaseModel):
    menu_item_name: str = Field(min_length=1, max_length=200)
    quantity: float = Field(ge=0, le=100000)


class NowcastIn(BaseModel):
    # Local time of the check. Defaults to now in the location's time zone. A time without a zone is local time.
    as_of: Optional[datetime] = None
    # Units sold so far today, per item. Leave empty to use today's item sales (Square sync or manual entry).
    sales: Optional[List[SoldSoFar]] = Field(default=None, max_length=500)
    apply: bool = True          # False = report only: log nothing, change nothing


def _alert_out(a: IntradayVelocityAlert) -> dict:
    return {
        "id": a.id, "alert_date": a.alert_date.isoformat(), "menu_item_name": a.menu_item_name,
        "daypart": a.daypart, "as_of": a.as_of, "sold_so_far": a.sold_so_far, "expected_so_far": a.expected_so_far,
        "velocity_ratio": a.velocity_ratio, "applied_factor": a.applied_factor,
        "baseline_qty": a.baseline_qty, "nowcast_qty": a.nowcast_qty, "source": a.source, "created_at": a.created_at,
    }


@router.post("/nowcast/{location_id}")
def nowcast(
    location_id: int,
    req: Optional[NowcastIn] = None,
    current_user: User = Depends(RoleRequired(*MANAGE_ROLES)),
    _plan: User = Depends(require_feature("forecasting")),
    db: Session = Depends(get_db),
):
    req = req or NowcastIn()
    org_id = current_user.organization_id
    loc = get_location_or_404(db, current_user, location_id)
    tz = ZoneInfo(loc.timezone or "America/New_York")
    if req.as_of is None:
        as_of = datetime.now(tz)
    elif req.as_of.tzinfo is None:
        as_of = req.as_of.replace(tzinfo=tz)
    else:
        as_of = req.as_of.astimezone(tz)
    d = as_of.date()
    if d > local_today(loc.timezone) + timedelta(days=1):
        raise HTTPException(status_code=400, detail="as_of can't be in the future.")
    hour = da.local_hour(as_of)

    eff = da.effective_forecasts(db, org_id, loc.id, d, d)
    if not eff:
        raise HTTPException(status_code=409, detail=f"No forecast for {d.isoformat()}. Generate a demand forecast first.")

    if req.sales is not None:
        sold, source = {}, "request"
        for s in req.sales:
            k = s.menu_item_name.strip().lower()
            sold[k] = sold.get(k, 0.0) + s.quantity
    else:
        sold, source = da.sales_so_far(db, org_id, loc.id, d), "item_sales"

    checked, spikes = [], []
    for e in eff:
        key = e["menu_item_name"].strip().lower()
        r = da.nowcast_item(e["menu_item_name"], e["override_qty"], e["daypart_share"], sold.get(key, 0.0), hour)
        item = {"menu_item_name": r.menu_item_name, "forecast_qty": r.forecast_qty, "sold_so_far": r.sold_so_far,
                "expected_so_far": r.expected_so_far, "velocity_ratio": r.ratio, "spike": r.spike,
                "current_daypart": r.current_daypart, "applied_factor": r.factor, "nowcast_qty": r.nowcast_qty,
                "reason": r.reason, "by_daypart": r.by_daypart}
        checked.append(item)
        if r.spike:
            spikes.append(item)
            if req.apply:
                a = IntradayVelocityAlert(
                    organization_id=org_id, location_id=loc.id, alert_date=d, menu_item_name=e["menu_item_name"],
                    daypart=r.current_daypart, as_of=as_of, sold_so_far=r.sold_so_far,
                    expected_so_far=r.expected_so_far, velocity_ratio=r.ratio, applied_factor=r.factor,
                    baseline_qty=r.forecast_qty, nowcast_qty=r.nowcast_qty, source=source, created_by=current_user.id)
                db.add(a)
                db.flush()
                item["alert_id"] = a.id
    forecast_keys = {e["menu_item_name"].strip().lower() for e in eff}
    unforecast = sorted(k for k, q in sold.items() if q > 0 and k not in forecast_keys)

    prep = None
    if spikes and req.apply:
        prep = da.build_prep_plan(db, org_id, loc.id, d)
        db.add(AuditLog(organization_id=org_id, user_id=current_user.id, action="intraday_nowcast",
                        entity_type="Location", entity_id=loc.id,
                        changes=", ".join(f"{s['menu_item_name']} {s['velocity_ratio']:.2f}x" for s in spikes)))
    db.commit()
    return {
        "location_id": loc.id, "date": d.isoformat(), "as_of": as_of.isoformat(), "sales_source": source,
        "spike_threshold": da.SPIKE_RATIO, "spikes": spikes, "checked": checked,
        "items_without_forecast": unforecast, "applied": bool(req.apply), "prep": prep,
    }


@router.get("/velocity-alerts")
def velocity_alerts(
    location_id: int,
    alert_date: Optional[date] = None,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    loc = get_location_or_404(db, current_user, location_id)
    d = alert_date or local_today(loc.timezone)
    rows = db.query(IntradayVelocityAlert).filter(
        IntradayVelocityAlert.organization_id == current_user.organization_id,
        IntradayVelocityAlert.location_id == loc.id,
        IntradayVelocityAlert.alert_date == d,
    ).order_by(IntradayVelocityAlert.id.desc()).all()
    return [_alert_out(a) for a in rows]
