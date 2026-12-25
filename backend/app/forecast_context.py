"""
Database inputs for the item forecast engine (app.ml.item_forecast.ForecastContext):

  groups         menu item -> substitution_group, from this location's menus
  future_promos  planned PROMO overrides in the forecast window, per date and item
  depletion      dates an ingredient in an item's recipe ran out, from the stock movement log
  hourly         hourly item sales recorded from POS syncs (Square)
  service_levels cost-based prep level per dish (app.ml.forecast_quality), only when forecasting
  closures       dates the store is closed (left out of training; forecast zero)
"""
from datetime import date, timedelta
from typing import Dict, Optional, Tuple

import pandas as pd
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.ml.demand_cleaning import depletion_dates, item_depletion
from app.ml.item_forecast import ForecastContext
from app.models.db_models import (
    DemandOverride, ItemSaleHourly, Menu, MenuItem, OverrideType, Recipe, StockMovement,
)


def substitution_groups(db: Session, org_id: int, location_id: int) -> Dict[str, str]:
    rows = db.query(MenuItem.dish_name, MenuItem.substitution_group).join(Menu, Menu.id == MenuItem.menu_id).filter(
        Menu.organization_id == org_id, Menu.location_id == location_id,
        MenuItem.substitution_group.isnot(None), MenuItem.substitution_group != "",
    ).all()
    return {n.strip().lower(): g for n, g in rows}


def planned_promos(db: Session, org_id: int, location_id: int, start: date, end: date) -> Dict[Tuple[date, str], dict]:
    """
    Active PROMO overrides overlapping [start, end] (this location or org-wide).
    own=True only when the override is discount-only (multiplier 1, no unit boost): the model then estimates the
    item's own lift. With a manager multiplier the item's own lift is already set by hand, so only same-group
    siblings react to it.
    """
    rows = db.query(DemandOverride).filter(
        DemandOverride.organization_id == org_id,
        DemandOverride.is_active.is_(True),
        DemandOverride.override_type == OverrideType.PROMO,
        DemandOverride.start_date <= end, DemandOverride.end_date >= start,
        or_(DemandOverride.location_id == location_id, DemandOverride.location_id.is_(None)),
    ).all()
    out: Dict[Tuple[date, str], dict] = {}
    for o in rows:
        discount_only = abs(float(o.multiplier or 1.0) - 1.0) < 1e-9 and not (o.additive_units or 0)
        d = max(o.start_date, start)
        while d <= min(o.end_date, end):
            k = (d, o.menu_item_name.strip().lower())
            prev = out.get(k, {"own": False, "disc": 0.0})
            out[k] = {"own": prev["own"] or discount_only, "disc": max(prev["disc"], float(o.discount_pct or 0.0)),
                      "label": o.label or prev.get("label")}
            d += timedelta(days=1)
    return out


def ingredient_stockouts(db: Session, org_id: int, location_id: int) -> Dict[str, set]:
    moves = db.query(StockMovement.ingredient_id, StockMovement.movement_date, StockMovement.movement_type,
                     StockMovement.quantity).filter(
        StockMovement.organization_id == org_id, StockMovement.location_id == location_id,
    ).order_by(StockMovement.movement_date, StockMovement.id).all()
    out = kitchen_sold_out_days(db, org_id, location_id)
    if not moves:
        return out
    links = db.query(Recipe.ingredient_id, MenuItem.dish_name).join(MenuItem, MenuItem.id == Recipe.menu_item_id) \
        .join(Menu, Menu.id == MenuItem.menu_id).filter(
            Menu.organization_id == org_id, Menu.location_id == location_id, Recipe.ingredient_id.isnot(None),
        ).all()
    for item, days in item_depletion(depletion_dates([tuple(m) for m in moves]), [tuple(l) for l in links]).items():
        out.setdefault(item, set()).update(days)
    return out


def kitchen_sold_out_days(db: Session, org_id: int, location_id: int) -> Dict[str, set]:
    """Days staff confirmed a dish sold out (or recorded it ran out). They are treated like an ingredient stock-out,
    so a day cut short isn't read as low demand (see app.ml.demand_cleaning)."""
    from app.models.db_models import PrepTask
    rows = db.query(PrepTask.menu_item_name, PrepTask.prep_date).filter(
        PrepTask.organization_id == org_id, PrepTask.location_id == location_id,
        (PrepTask.sold_out.is_(True)) | (PrepTask.shortage_qty > 0),
    ).all()
    out: Dict[str, set] = {}
    for name, d in rows:
        out.setdefault(name.strip().lower(), set()).add(d)
    return out


def hourly_sales(db: Session, org_id: int, location_id: int) -> Optional[pd.DataFrame]:
    rows = db.query(ItemSaleHourly.sale_date, ItemSaleHourly.hour, ItemSaleHourly.menu_item_name,
                    ItemSaleHourly.quantity).filter(
        ItemSaleHourly.organization_id == org_id, ItemSaleHourly.location_id == location_id,
    ).all()
    if not rows:
        return None
    return pd.DataFrame(rows, columns=["sale_date", "hour", "menu_item_name", "quantity"])


def location_weather(db: Session, org_id: int, location_id: int, end: date) -> Dict[date, dict]:
    """Cached + freshly fetched weather from the first sale to `end`. Empty when the store has no coordinates."""
    from sqlalchemy import func
    from app.models.db_models import ItemSale, Location
    from app.us_calendar import local_today
    from app.weather import ensure_weather
    loc = db.query(Location).filter(Location.id == location_id, Location.organization_id == org_id).first()
    if loc is None:
        return {}
    first = db.query(func.min(ItemSale.sale_date)).filter(
        ItemSale.organization_id == org_id, ItemSale.location_id == location_id).scalar()
    today = local_today(loc.timezone)
    try:
        return ensure_weather(db, loc, first or today, end, today)
    except Exception:       # weather is optional: whatever goes wrong here, the forecast still runs without it
        import logging
        logging.getLogger("uvicorn.error").exception("[Weather] unexpected failure for location %s", location_id)
        db.rollback()
        return {}


def closure_days(db: Session, org_id: int, location_id: int) -> Dict[date, str]:
    """Every date covered by a store closure -> reason."""
    from app.models.db_models import StoreClosure
    out: Dict[date, str] = {}
    for c in db.query(StoreClosure).filter(StoreClosure.organization_id == org_id,
                                           StoreClosure.location_id == location_id).all():
        d = c.start_date
        while d <= c.end_date and (d - c.start_date).days <= 366:
            out[d] = c.reason or ""
            d += timedelta(days=1)
    return out


def service_levels(db: Session, org_id: int, location_id: int, as_of: date) -> Dict[str, dict]:
    """Cost-based service level per dish (lower-case name) for dishes whose price and costs are known."""
    from app import profit as pf
    from app.ml.forecast_quality import service_level
    from app.models.db_models import Organization
    org = db.query(Organization).filter(Organization.id == org_id).first()
    if org is None:
        return {}
    prof = pf.dish_profitability(db, org, location_id, as_of - timedelta(days=27), as_of)
    menu = {m.dish_name.strip().lower(): m for m in _menu_items(db, org_id, location_id)}
    out = {}
    for d in prof["dishes"]:
        k = d["dish"].strip().lower()
        if d["cost_source"] == "missing" or k not in menu:
            continue
        sl = service_level(d["contribution_per_serving"], d["ingredient_cost"], menu[k].shelf_life_hours)
        if sl:
            out[k] = sl
    return out


def _menu_items(db: Session, org_id: int, location_id: int):
    from app.requirements_calc import menu_items_for_location
    return list(menu_items_for_location(db, org_id, location_id).values())


def build_context(db: Session, org_id: int, location_id: int, start: date, end: date,
                  include_promos: bool = True, include_weather: bool = False,
                  include_service_levels: bool = False) -> ForecastContext:
    return ForecastContext(
        groups=substitution_groups(db, org_id, location_id),
        future_promos=planned_promos(db, org_id, location_id, start, end) if include_promos else {},
        depletion=ingredient_stockouts(db, org_id, location_id),
        hourly=hourly_sales(db, org_id, location_id),
        weather=location_weather(db, org_id, location_id, end) if include_weather else {},
        service_levels=service_levels(db, org_id, location_id, start - timedelta(days=1)) if include_service_levels else {},
        closures=closure_days(db, org_id, location_id),
        level_skip_days=past_event_days(db, org_id, location_id, start),
    )


def past_event_days(db: Session, org_id: int, location_id: int, before: date) -> set:
    """Days before `before` with an active local event at this store. The event's lift is added on top of the
    forecast for future event days (app.local_events), so past event days are left out of the recent demand level;
    otherwise a carnival last weekend would raise every weekend of the next month."""
    from app.models.db_models import LocalEvent
    out = set()
    for s, e in db.query(LocalEvent.start_date, LocalEvent.end_date).filter(
            LocalEvent.organization_id == org_id, LocalEvent.location_id == location_id,
            LocalEvent.is_active.is_(True), LocalEvent.start_date < before).all():
        d = s
        while d <= min(e, before - timedelta(days=1)):
            out.add(d)
            d += timedelta(days=1)
    return out
