"""
Franchise / HQ and individual store dashboards. Every figure comes from stored records.

  GET /hq/overview        consolidated KPIs + per-location comparison + alerts
  GET /hq/overview.csv    the comparison table as CSV
  GET /hq/store/{id}      single-store operating view for today / tomorrow
"""
import csv
import io
from collections import defaultdict
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.access import get_location_or_404, require_feature, visible_locations
from app.database import get_db
from app.middleware import CurrentUser
from app.ml.item_forecast import error_metrics
from app.channel_mix import ALL, location_mix, public_mix, share_for, valid_channel
from app.prep_rules import labor_summary
from app.models.db_models import (
    Ingredient, IntradayVelocityAlert, Inventory, ItemForecast, ItemSale, Menu, MenuItem, PrepTask, Region,
    StockMovement, User, WasteRecord,
)
from app import demand_adjust as da
from app.demand_adjust import effective_forecasts, effective_servings
from app.us_calendar import local_today
from app.markets import fmt_day

router = APIRouter(prefix="/hq", tags=["hq"])

MISSING_LOOKBACK_DAYS = 7
PARTIAL_DAY_SHARE = 0.2


def missing_sales_days(db: Session, org_id: int, location_id: int, today: date) -> list:
    """
    Days in the last week (not today) with no sales entered and no closure recorded, for a store that does enter
    sales (some in the 4 weeks before). A missing day would otherwise be read as a day nobody came.
    """
    missing, _ = sales_entry_gaps(db, org_id, location_id, today)
    return missing


def sales_entry_gaps(db: Session, org_id: int, location_id: int, today: date):
    """
    (missing, partial) days in the last week, not counting today or recorded closures. Missing: no sales entered.
    Partial: under PARTIAL_DAY_SHARE of the store's usual daily total (the median of the 4 weeks before), which
    usually means only part of the day was entered. Both would be read by the forecast as quiet days.
    Only for stores that already enter sales regularly.
    """
    from statistics import median
    from app.models.db_models import StoreClosure
    since = today - timedelta(days=MISSING_LOOKBACK_DAYS)
    rows = db.query(ItemSale.sale_date, func.sum(ItemSale.quantity)).filter(
        ItemSale.organization_id == org_id, ItemSale.location_id == location_id,
        ItemSale.sale_date >= today - timedelta(days=MISSING_LOOKBACK_DAYS + 28), ItemSale.sale_date < today,
    ).group_by(ItemSale.sale_date).all()
    totals = {d: float(q or 0) for d, q in rows}
    earlier = [q for d, q in totals.items() if d < since]
    if not earlier:
        return [], []                                # new store or no regular entry yet: nothing to compare with
    usual = median(earlier)
    closed = set()
    for c in db.query(StoreClosure).filter(StoreClosure.organization_id == org_id, StoreClosure.location_id == location_id,
                                           StoreClosure.end_date >= since, StoreClosure.start_date < today).all():
        d = max(c.start_date, since)
        while d <= min(c.end_date, today - timedelta(days=1)):
            closed.add(d)
            d += timedelta(days=1)
    days = [since + timedelta(days=i) for i in range(MISSING_LOOKBACK_DAYS)]
    missing = [d for d in days if d not in totals and d not in closed]
    partial = [d for d in days if d in totals and d not in closed and usual > 0 and totals[d] < PARTIAL_DAY_SHARE * usual]
    return missing, partial


def _category_items(db, org_id, category):
    if not category:
        return None
    rows = db.query(MenuItem.dish_name).join(Menu, Menu.id == MenuItem.menu_id).filter(
        Menu.organization_id == org_id, func.lower(MenuItem.category) == category.lower()).all()
    return {r[0].strip().lower() for r in rows}


def _location_metrics(db, org_id, loc, start, end, items_filter):
    def item_ok(name):
        return items_filter is None or name.strip().lower() in items_filter

    sales = db.query(ItemSale.menu_item_name, func.sum(ItemSale.quantity), func.sum(ItemSale.revenue)).filter(
        ItemSale.organization_id == org_id, ItemSale.location_id == loc.id,
        ItemSale.sale_date >= start, ItemSale.sale_date <= end).group_by(ItemSale.menu_item_name).all()
    units = sum(float(q or 0) for n, q, _ in sales if item_ok(n))
    revenue = sum(float(r or 0) for n, _, r in sales if item_ok(n))
    has_revenue = any(r is not None for n, _, r in sales if item_ok(n))

    waste = db.query(func.sum(WasteRecord.waste_cost), func.sum(WasteRecord.waste_lbs), func.count(WasteRecord.id)).filter(
        WasteRecord.organization_id == org_id, WasteRecord.location_id == loc.id,
        WasteRecord.waste_date >= start, WasteRecord.waste_date <= end).first()
    purchases = db.query(func.sum(StockMovement.total_cost)).filter(
        StockMovement.organization_id == org_id, StockMovement.location_id == loc.id,
        StockMovement.movement_type == "purchase",
        StockMovement.movement_date >= start, StockMovement.movement_date <= end).scalar()
    inv = db.query(Inventory, Ingredient).join(Ingredient, Ingredient.id == Inventory.ingredient_id).filter(
        Inventory.organization_id == org_id, Inventory.location_id == loc.id).all()
    exposure = sum((i.current_stock or 0) * (g.unit_cost or 0) for i, g in inv)
    low_stock = sum(1 for i, _ in inv if i.reorder_level and (i.current_stock or 0) < i.reorder_level)

    # forecast accuracy over the window (only days that have sales recorded)
    fc = db.query(ItemForecast).filter(ItemForecast.organization_id == org_id, ItemForecast.location_id == loc.id,
                                       ItemForecast.channel == "ALL",
                                       ItemForecast.forecast_date >= start, ItemForecast.forecast_date <= end).all()
    actual = defaultdict(float)
    days_with_sales = set()
    for r in db.query(ItemSale.sale_date, ItemSale.menu_item_name, func.sum(ItemSale.quantity)).filter(
            ItemSale.organization_id == org_id, ItemSale.location_id == loc.id,
            ItemSale.sale_date >= start, ItemSale.sale_date <= end).group_by(ItemSale.sale_date, ItemSale.menu_item_name):
        actual[(r[0], r[1].lower())] += float(r[2] or 0)
        days_with_sales.add(r[0])
    # A day where most forecast dishes have no sales at all is usually an incomplete upload, not a bad forecast:
    # it is left out of the accuracy and counted in forecast_days_skipped.
    fc_by_day = defaultdict(list)
    for f in fc:
        if f.forecast_date in days_with_sales and item_ok(f.menu_item_name):
            fc_by_day[f.forecast_date].append(f)
    pairs, skipped = [], 0
    for d, rows in fc_by_day.items():
        covered = sum(1 for f in rows if (d, f.menu_item_name.lower()) in actual)
        if covered < 0.5 * len(rows):
            skipped += 1
            continue
        pairs += [(actual.get((d, f.menu_item_name.lower()), 0.0), f.predicted_qty) for f in rows]
    acc = error_metrics([a for a, _ in pairs], [p for _, p in pairs]) if pairs else None

    # forward-looking demand (next 7 days), valued at each item's average realized price
    today = local_today(loc.timezone)
    # next 7 days with active promo / spike overrides applied
    nxt_totals = defaultdict(float)
    for _, n, q in effective_servings(db, org_id, loc.id, today + timedelta(days=1), today + timedelta(days=7)):
        nxt_totals[n] += q
    nxt = list(nxt_totals.items())
    price = {n.lower(): (float(r) / float(q)) for n, q, r in sales if q and r}
    fc_units = sum(float(q or 0) for n, q in nxt if item_ok(n))
    fc_sales = sum(float(q or 0) * price.get(n.lower(), 0) for n, q in nxt if item_ok(n)) if price else None

    waste_cost = float(waste[0] or 0) if waste and waste[2] else None
    return {
        "location_id": loc.id, "name": loc.name, "city": loc.city, "state": loc.state, "region_id": loc.region_id,
        "units_sold": round(units, 1), "sales_usd": round(revenue, 2) if has_revenue else None,
        "forecast_units_next_7d": round(fc_units, 1) if nxt else None,
        "forecast_sales_next_7d_usd": round(fc_sales, 2) if fc_sales else None,
        "food_purchases_usd": round(float(purchases), 2) if purchases else None,
        "inventory_value_usd": round(exposure, 2) if inv else None,
        "waste_cost_usd": waste_cost,
        "waste_lbs": round(float(waste[1] or 0), 2) if waste and waste[2] else None,
        "waste_pct_of_sales": round(waste_cost / revenue * 100, 2) if waste_cost and has_revenue and revenue else None,
        "forecast_wape": acc["wape"] if acc else None,
        "forecast_bias_pct": acc["bias_pct"] if acc else None,
        "forecast_days_skipped": skipped,
        "low_stock_items": low_stock,
    }


def _alerts(rows):
    alerts = []
    with_pct = [r["waste_pct_of_sales"] for r in rows if r["waste_pct_of_sales"] is not None]
    median = sorted(with_pct)[len(with_pct) // 2] if with_pct else None
    for r in rows:
        if r["low_stock_items"]:
            alerts.append({"location_id": r["location_id"], "severity": "high", "type": "low_stock",
                           "message": f"{r['name']}: {r['low_stock_items']} "
                                      f"{'ingredient is' if r['low_stock_items'] == 1 else 'ingredients are'} running low."})
        if r["forecast_bias_pct"] is not None and r["forecast_bias_pct"] > 0.10:
            alerts.append({"location_id": r["location_id"], "severity": "medium", "type": "over_forecast",
                           "message": f"{r['name']}: forecasts ran {r['forecast_bias_pct']:.0%} above actual sales (overproduction risk)."})
        if r["forecast_bias_pct"] is not None and r["forecast_bias_pct"] < -0.10:
            alerts.append({"location_id": r["location_id"], "severity": "medium", "type": "under_forecast",
                           "message": f"{r['name']}: forecasts ran {abs(r['forecast_bias_pct']):.0%} below actual sales (stockout risk)."})
        if median and r["waste_pct_of_sales"] and len(with_pct) >= 3 and r["waste_pct_of_sales"] > 1.5 * median:
            alerts.append({"location_id": r["location_id"], "severity": "medium", "type": "high_waste",
                           "message": f"{r['name']}: waste is {r['waste_pct_of_sales']:.1f}% of sales vs a {median:.1f}% group median."})
    return sorted(alerts, key=lambda a: a["severity"] != "high")


def _sum(rows, key):
    vals = [r[key] for r in rows if r[key] is not None]
    return round(sum(vals), 2) if vals else None


def build_overview(db, user, start, end, region_id, location_id, category):
    locs = visible_locations(db, user)
    if region_id:
        locs = [l for l in locs if l.region_id == region_id]
    if location_id:
        locs = [l for l in locs if l.id == location_id]
    items_filter = _category_items(db, user.organization_id, category)
    rows = [_location_metrics(db, user.organization_id, l, start, end, items_filter) for l in locs]
    regions = {r.id: r.name for r in db.query(Region).filter(Region.organization_id == user.organization_id)}
    for r in rows:
        r["region"] = regions.get(r["region_id"])
    sales_total = _sum(rows, "sales_usd")
    waste_total = _sum(rows, "waste_cost_usd")
    return {
        "start": start.isoformat(), "end": end.isoformat(),
        "filters": {"region_id": region_id, "location_id": location_id, "category": category},
        "totals": {
            "locations": len(rows), "sales_usd": sales_total, "units_sold": _sum(rows, "units_sold"),
            "forecast_sales_next_7d_usd": _sum(rows, "forecast_sales_next_7d_usd"),
            "food_purchases_usd": _sum(rows, "food_purchases_usd"),
            "inventory_value_usd": _sum(rows, "inventory_value_usd"),
            "waste_cost_usd": waste_total,
            "waste_pct_of_sales": round(waste_total / sales_total * 100, 2) if waste_total and sales_total else None,
        },
        "locations": rows, "alerts": _alerts(rows),
        "regions": [{"id": k, "name": v} for k, v in regions.items()],
    }


def _dates(start, end, days):
    end = end or date.today()
    start = start or end - timedelta(days=max(days, 1) - 1)
    if start > end:
        raise HTTPException(status_code=400, detail="start must be before end")
    if (end - start).days > 366:
        raise HTTPException(status_code=400, detail="Choose a range of one year or less")
    return start, end


@router.get("/overview")
def overview(start: Optional[date] = None, end: Optional[date] = None, days: int = 30,
             region_id: Optional[int] = None, location_id: Optional[int] = None, category: Optional[str] = None,
             current_user: User = Depends(require_feature("multi_location_dashboard")), db: Session = Depends(get_db)):
    s, e = _dates(start, end, days)
    return build_overview(db, current_user, s, e, region_id, location_id, category)


@router.get("/overview.csv")
def overview_csv(start: Optional[date] = None, end: Optional[date] = None, days: int = 30,
                 region_id: Optional[int] = None, category: Optional[str] = None,
                 current_user: User = Depends(require_feature("multi_location_dashboard")),
                 db: Session = Depends(get_db)):
    s, e = _dates(start, end, days)
    data = build_overview(db, current_user, s, e, region_id, None, category)
    cols = ["name", "region", "city", "state", "sales_usd", "units_sold", "forecast_sales_next_7d_usd",
            "food_purchases_usd", "inventory_value_usd", "waste_cost_usd", "waste_lbs", "waste_pct_of_sales",
            "forecast_wape", "forecast_bias_pct", "low_stock_items"]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([f"FoodFlow AI location report {fmt_day(data['start'])} to {fmt_day(data['end'])}"])
    w.writerow(cols)
    for r in data["locations"]:
        w.writerow([r.get(c) for c in cols])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=foodflow_locations_{fmt_day(data['start'])}_{fmt_day(data['end'])}.csv"})


@router.get("/store/{location_id}")
def store(location_id: int, channel: str = "ALL", current_user: User = Depends(CurrentUser()),
          db: Session = Depends(get_db)):
    try:
        channel = valid_channel(channel)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    loc = get_location_or_404(db, current_user, location_id)
    org = current_user.organization_id
    today = local_today(loc.timezone)
    tomorrow = today + timedelta(days=1)
    # channel=ALL is total demand; the others are each item's share of it from its recent channel mix
    mix = location_mix(db, org, loc.id, today)
    from app.channel_mix import model_shares, share_for_day
    mshares = model_shares(db, org, loc.id, today, tomorrow)       # channel models first, then the recent mix
    channel_available = channel == ALL or bool(mix.get("available")) or bool(mshares)

    def part(f: dict, key: str):
        v = f[key]
        share = share_for_day(mshares, mix, f["date"], f["menu_item_name"], channel)[0]
        return v if v is None or share is None else round(v * share, 2)

    sold_today = db.query(func.sum(ItemSale.quantity), func.sum(ItemSale.revenue)).filter(
        ItemSale.organization_id == org, ItemSale.location_id == loc.id, ItemSale.sale_date == today).first()
    # Forecasts with active promo / spike overrides and intraday nowcasts applied
    fc = sorted(effective_forecasts(db, org, loc.id, tomorrow, tomorrow), key=lambda e: -e["predicted_qty"])
    today_fc = sorted(effective_forecasts(db, org, loc.id, today, today), key=lambda e: -e["predicted_qty"])
    overrides_today = da.active_overrides(db, org, loc.id, today, today)
    alerts_today = db.query(IntradayVelocityAlert).filter(
        IntradayVelocityAlert.organization_id == org, IntradayVelocityAlert.location_id == loc.id,
        IntradayVelocityAlert.alert_date == today).order_by(IntradayVelocityAlert.id.desc()).all()
    # Items a manager can boost: anything forecast this week, plus this location's menu
    item_names = {e["menu_item_name"].strip().lower(): e["menu_item_name"].strip()
                  for e in effective_forecasts(db, org, loc.id, today, today + timedelta(days=7))}
    menu_rows = db.query(MenuItem.id, MenuItem.dish_name).join(Menu, Menu.id == MenuItem.menu_id).filter(
        Menu.organization_id == org, Menu.location_id == loc.id).all()
    menu_ids = {n.strip().lower(): i for i, n in menu_rows}
    for _, n in menu_rows:
        item_names.setdefault(n.strip().lower(), n.strip())
    override_items = [{"menu_item_name": n, "menu_item_id": menu_ids.get(k)}
                      for k, n in sorted(item_names.items())]
    tasks = db.query(PrepTask).filter(PrepTask.organization_id == org, PrepTask.location_id == loc.id,
                                      PrepTask.prep_date == today).all()
    inv = db.query(Inventory, Ingredient).join(Ingredient, Ingredient.id == Inventory.ingredient_id).filter(
        Inventory.organization_id == org, Inventory.location_id == loc.id).all()
    waste7 = db.query(WasteRecord).filter(WasteRecord.organization_id == org, WasteRecord.location_id == loc.id,
                                          WasteRecord.waste_date > today - timedelta(days=7)).all()
    low = [{"ingredient": g.name, "on_hand": i.current_stock, "reorder_level": i.reorder_level, "unit": g.unit}
           for i, g in inv if i.reorder_level and (i.current_stock or 0) < i.reorder_level]

    # severity drives the colour in the app: high = red (act now), medium = yellow (soon), low = blue (info)
    def plural(n, one, many):
        return f"{n} {one if n == 1 else many}"

    actions = []
    if not fc:
        actions.append({"type": "forecast", "severity": "medium", "count": None,
                        "message": "No forecast for tomorrow yet. Update the forecast.", "link": "/forecast"})
    if not tasks and fc:
        actions.append({"type": "prep", "severity": "medium", "count": None,
                        "message": "Make today's prep list from the forecast.", "link": "/prep"})
    active = [t for t in tasks if (t.planned_qty or 0) > 0]      # tasks covered by carry-over have nothing to make
    pending = [t for t in active if t.status == "pending"]
    if pending:
        actions.append({"type": "prep", "severity": "medium", "count": len(pending),
                        "message": f"{plural(len(pending), 'dish', 'dishes')} still to make today.", "link": "/prep"})
    missing, partial = sales_entry_gaps(db, org, loc.id, today)

    def days_txt(ds):
        return ", ".join(d.strftime("%a %d-%m-%Y") for d in ds[:4]) + (f" and {len(ds) - 4} more" if len(ds) > 4 else "")
    if missing:
        actions.append({"type": "missing_sales", "severity": "medium", "count": len(missing),
                        "message": f"No sales entered for {days_txt(missing)}. Add them, or mark the store closed, so "
                                   "the forecast doesn't read them as quiet days.", "link": "/import", "dates": [d.isoformat() for d in missing]})
    if partial:
        actions.append({"type": "missing_sales", "severity": "medium", "count": len(partial), "partial": True,
                        "message": f"Sales look incomplete for {days_txt(partial)} (far below a usual day). Add the "
                                   "rest so the forecast doesn't read them as quiet days.", "link": "/import"})
    from app.routers.forecast_quality import location_drift
    dr = location_drift(db, org, loc.id, today)
    if dr["status"] == "drift":
        actions.append({"type": "forecast", "severity": "medium", "count": None, "message": dr["message"],
                        "link": "/forecast"})

    return {
        "location": {"id": loc.id, "name": loc.name, "timezone": loc.timezone, "today": today.isoformat()},
        "today_sales": {"units": float(sold_today[0]) if sold_today and sold_today[0] is not None else None,
                        "revenue_usd": float(sold_today[1]) if sold_today and sold_today[1] is not None else None},
        "channel": channel, "channel_available": channel_available,
        "channel_mix": public_mix(mix, [f["menu_item_name"] for f in fc]),
        "tomorrow_forecast": [{"menu_item_name": f["menu_item_name"], "predicted_qty": part(f, "predicted_qty"),
                               "lower_qty": part(f, "lower_qty"), "upper_qty": part(f, "upper_qty"),
                               "baseline_qty": part(f, "baseline_qty"), "explanation_tags": f["explanation_tags"],
                               "data_sufficiency": f["row"].data_sufficiency} for f in (fc if channel_available else [])],
        "today_forecast": [{"menu_item_name": f["menu_item_name"], "predicted_qty": part(f, "predicted_qty"),
                            "baseline_qty": part(f, "baseline_qty"), "explanation_tags": f["explanation_tags"]}
                           for f in (today_fc if channel_available else [])],
        "active_overrides": [{"id": o.id, "menu_item_name": o.menu_item_name, "tag": da.override_tag(o),
                              "override_type": da.override_type_value(o), "daypart": o.daypart,
                              "start_date": o.start_date.isoformat(), "end_date": o.end_date.isoformat(),
                              "all_locations": o.location_id is None, "notes": o.notes} for o in overrides_today],
        "velocity_alerts": [{"id": a.id, "menu_item_name": a.menu_item_name, "velocity_ratio": a.velocity_ratio,
                             "sold_so_far": a.sold_so_far, "expected_so_far": a.expected_so_far,
                             "baseline_qty": a.baseline_qty, "nowcast_qty": a.nowcast_qty, "daypart": a.daypart,
                             "as_of": a.as_of} for a in alerts_today],
        "override_items": override_items,
        "prep": {"total": len(active), "done": sum(t.status == "done" for t in active)},
        "labor_today": labor_summary(tasks),
        "low_stock": low,
        "inventory_value_usd": round(sum((i.current_stock or 0) * (g.unit_cost or 0) for i, g in inv), 2) if inv else None,
        "waste_last_7d": {"records": len(waste7),
                          "lbs": round(sum(w.waste_lbs or 0 for w in waste7), 2),
                          "cost_usd": round(sum(w.waste_cost or 0 for w in waste7), 2)},
        "actions": actions,
    }
