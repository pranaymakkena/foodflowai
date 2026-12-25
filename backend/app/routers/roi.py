"""
ROI and financial impact.

Three clearly separated figures:
  addressable waste  cost of waste logged as overproduction in the current period. This is
                     what better forecasting targets; it is NOT counted as savings.
  estimated savings  baseline vs current waste cost, allowed to use fallback costs ($/lb) or
                     an implicit baseline (the period just before).
  verified savings   only when (a) the customer set an explicit baseline, (b) both periods
                     have at least MIN_DAYS of data, and (c) >= 80% of waste cost in both
                     periods comes from actual recorded costs.

  waste savings = baseline waste cost (scaled to the current period) − current waste cost
                  scaled by sales when both periods have sales, otherwise by days
  net benefit   = verified savings − FoodFlow AI subscription cost for the period
  ROI %         = net benefit / subscription cost × 100
"""
import csv
import io
from datetime import date, timedelta
from html import escape
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, model_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.access import LEGACY_PLAN_CODES, PLANS, accessible_location_ids, get_location_or_404, plan_state, require_feature
from app.database import get_db
from app.middleware import RoleRequired
from app.models.db_models import (
    Ingredient, ItemSale, Organization, RoiBaseline, Subscription, SubscriptionStatus, User, WasteRecord,
)
from app.markets import KG_PER_LB, fmt_day, format_money, market_info, org_market, plan_price_minor
from app.units import convert

router = APIRouter(prefix="/roi", tags=["roi"])

FALLBACK_COST_PER_LB = 3.00                       # US: used only when a waste record has no cost and no ingredient price
FALLBACK_COST_PER_KG_IN = 150.0                   # India: rupees per kg, same purpose. Always flagged as an estimate.


def _fallback_per_lb(market: str) -> float:
    return FALLBACK_COST_PER_KG_IN * KG_PER_LB if market == "IN" else FALLBACK_COST_PER_LB


def _fallback_text(market: str) -> str:
    if market == "IN":
        return f"{format_money(FALLBACK_COST_PER_KG_IN, 'INR')}/kg"
    return f"${FALLBACK_COST_PER_LB:.2f}/lb"
MIN_DAYS = 14
MIN_ACTUAL_COST_SHARE = 0.80
ADDRESSABLE_REASONS = {"overproduction"}


# ---------------------------------------------------------------------------
# Period measurement
# ---------------------------------------------------------------------------

def _scope(q, model, db, user, location_id):
    q = q.filter(model.organization_id == user.organization_id)
    if location_id:
        return q.filter(model.location_id == location_id)
    allowed = accessible_location_ids(db, user)
    return q if allowed is None else q.filter(model.location_id.in_(allowed))


def measure_period(db: Session, user: User, location_id: Optional[int], start: date, end: date) -> dict:
    """Waste cost, sales, and data quality for [start, end]."""
    fallback_per_lb = _fallback_per_lb(org_market(db, user.organization_id))
    ingredients = {i.name.strip().lower(): i for i in db.query(Ingredient).filter(
        Ingredient.organization_id == user.organization_id).all()}
    recs = _scope(db.query(WasteRecord), WasteRecord, db, user, location_id).filter(
        WasteRecord.waste_date >= start, WasteRecord.waste_date <= end).all()
    actual = derived = fallback = addressable = 0.0
    lbs = 0.0
    days_with_waste = set()
    for r in recs:
        lbs += r.waste_lbs or 0
        days_with_waste.add(r.waste_date)
        if r.waste_cost is not None and r.waste_cost > 0:
            cost = r.waste_cost
            actual += cost
        else:
            ing = ingredients.get((r.item_name or "").strip().lower())
            per_lb = convert(1, "lb", ing.unit) if ing and ing.unit_cost else None
            if per_lb is not None:
                cost = (r.waste_lbs or 0) * per_lb * ing.unit_cost
                derived += cost          # from the ingredient's recorded unit cost: counts as actual data
            else:
                cost = (r.waste_lbs or 0) * fallback_per_lb
                fallback += cost
        if r.reason in ADDRESSABLE_REASONS:
            addressable += cost
    total = actual + derived + fallback
    sales_q = _scope(db.query(func.sum(ItemSale.revenue), func.count(func.distinct(ItemSale.sale_date))),
                     ItemSale, db, user, location_id).filter(ItemSale.sale_date >= start, ItemSale.sale_date <= end)
    sales, sales_days = sales_q.first() or (None, 0)
    return {
        "start": start.isoformat(), "end": end.isoformat(), "days": (end - start).days + 1,
        "records": len(recs), "days_with_data": max(len(days_with_waste), int(sales_days or 0)),
        "waste_lbs": round(lbs, 2), "waste_cost_usd": round(total, 2),
        "actual_cost_share": round((actual + derived) / total, 3) if total else None,
        "fallback_cost_usd": round(fallback, 2), "addressable_waste_usd": round(addressable, 2),
        "sales_usd": round(float(sales), 2) if sales else None,
    }


def waste_savings(base: dict, cur: dict) -> tuple:
    """Returns (savings_usd, method). Positive means less waste than the baseline rate."""
    if base["sales_usd"] and cur["sales_usd"]:
        expected = base["waste_cost_usd"] / base["sales_usd"] * cur["sales_usd"]
        return round(expected - cur["waste_cost_usd"], 2), "waste as % of sales"
    expected = base["waste_cost_usd"] / base["days"] * cur["days"]
    return round(expected - cur["waste_cost_usd"], 2), "waste per day"


def subscription_cost(db: Session, org_id: int, days: int) -> tuple:
    st = plan_state(db, org_id)
    sub = db.query(Subscription).filter(Subscription.organization_id == org_id).first()
    market = org_market(db, org_id)
    zero = format_money(0, market_info(market)["currency"], 0)
    if st["state"] not in ("active", "past_due", "cancelling") or not sub:
        return 0.0, f"No paid subscription in this period ({st['state']}); subscription cost counted as {zero}."
    code = LEGACY_PLAN_CODES.get(st["plan_code"], st["plan_code"])
    code = code if code in PLANS else "starter"
    interval = sub.billing_interval or "month"
    unit = plan_price_minor(market, code, interval)
    if unit is None:
        return 0.0, "Enterprise pricing is custom; enter your contract cost to compute ROI."
    qty = sub.quantity or 1
    monthly = unit / 12 if interval == "year" else unit
    return round(monthly * qty / 100 * days / 30.4375, 2), None


def compute_roi(db: Session, user: User, location_id: Optional[int], start: date, end: date) -> dict:
    notes = []
    baseline = db.query(RoiBaseline).filter(
        RoiBaseline.organization_id == user.organization_id,
        RoiBaseline.location_id == location_id if location_id else RoiBaseline.location_id.is_(None),
    ).order_by(RoiBaseline.created_at.desc()).first()

    cur = measure_period(db, user, location_id, start, end)
    if baseline:
        base = measure_period(db, user, location_id, baseline.start_date, baseline.end_date)
        if baseline.manual_waste_cost_usd is not None:
            base.update(waste_cost_usd=baseline.manual_waste_cost_usd, actual_cost_share=1.0,
                        days_with_data=base["days"], sales_usd=baseline.manual_sales_usd or base["sales_usd"])
            notes.append("Baseline uses the waste cost you entered for that period.")
        baseline_source = "explicit"
    else:
        days = cur["days"]
        base = measure_period(db, user, location_id, start - timedelta(days=days), start - timedelta(days=1))
        baseline_source = "previous_period"
        notes.append("No baseline set: compared with the period just before. Set a baseline to get verified savings.")

    info = market_info(org_market(db, user.organization_id))
    result = {"currency": info["currency"], "period": cur, "baseline": base, "baseline_source": baseline_source,
              "addressable_waste_usd": cur["addressable_waste_usd"],
              "estimated_savings_usd": None, "verified_savings_usd": None, "savings_method": None,
              "subscription_cost_usd": 0.0, "net_benefit_usd": None, "roi_pct": None, "notes": notes}

    if cur["records"] == 0 and base["waste_cost_usd"] == 0:
        notes.append("No waste recorded yet. Log waste on the Waste page to measure impact.")
        return result

    est, method = waste_savings(base, cur)
    result["estimated_savings_usd"] = est
    result["savings_method"] = method
    if cur["fallback_cost_usd"] or base.get("fallback_cost_usd"):
        notes.append(f"Some waste had no cost or matching ingredient price; valued at {_fallback_text(org_market(db, user.organization_id))} (estimate only).")

    reasons = []
    if baseline_source != "explicit":
        reasons.append("no explicit baseline")
    if base["days_with_data"] < MIN_DAYS or cur["days_with_data"] < MIN_DAYS:
        reasons.append(f"fewer than {MIN_DAYS} days of data in a period")
    for label, p in (("baseline", base), ("current", cur)):
        if p["actual_cost_share"] is not None and p["actual_cost_share"] < MIN_ACTUAL_COST_SHARE:
            reasons.append(f"under {int(MIN_ACTUAL_COST_SHARE * 100)}% of {label} waste has actual costs")
    if not reasons:
        result["verified_savings_usd"] = est
    else:
        notes.append("Savings not verified: " + "; ".join(reasons) + ".")

    cost, cost_note = subscription_cost(db, user.organization_id, cur["days"])
    result["subscription_cost_usd"] = cost
    if cost_note:
        notes.append(cost_note)
    if result["verified_savings_usd"] is not None:
        result["net_benefit_usd"] = round(result["verified_savings_usd"] - cost, 2)
        result["roi_pct"] = round(result["net_benefit_usd"] / cost * 100, 1) if cost > 0 else None
    notes.append("Savings compare waste levels; they don't prove FoodFlow AI alone caused the change.")
    return result


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

class BaselineIn(BaseModel):
    location_id: Optional[int] = None
    start_date: date
    end_date: date
    manual_waste_cost_usd: Optional[float] = None
    manual_sales_usd: Optional[float] = None
    notes: Optional[str] = None

    @model_validator(mode="after")
    def _range(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        if (self.end_date - self.start_date).days + 1 < 7:
            raise ValueError("A baseline needs at least 7 days")
        return self


@router.post("/baseline")
def set_baseline(req: BaselineIn, current_user: User = Depends(RoleRequired("owner", "admin")),
                 db: Session = Depends(get_db)):
    if req.location_id:
        get_location_or_404(db, current_user, req.location_id)
    b = RoiBaseline(organization_id=current_user.organization_id, created_by_user_id=current_user.id,
                    **req.model_dump())
    db.add(b)
    db.commit()
    return {"id": b.id, "start_date": b.start_date.isoformat(), "end_date": b.end_date.isoformat()}


@router.get("/baseline")
def get_baseline(location_id: Optional[int] = None, current_user: User = Depends(require_feature("roi")),
                 db: Session = Depends(get_db)):
    b = db.query(RoiBaseline).filter(
        RoiBaseline.organization_id == current_user.organization_id,
        RoiBaseline.location_id == location_id if location_id else RoiBaseline.location_id.is_(None),
    ).order_by(RoiBaseline.created_at.desc()).first()
    if not b:
        return None
    return {"id": b.id, "location_id": b.location_id, "start_date": b.start_date.isoformat(),
            "end_date": b.end_date.isoformat(), "manual_waste_cost_usd": b.manual_waste_cost_usd,
            "manual_sales_usd": b.manual_sales_usd, "notes": b.notes, "created_at": b.created_at}


@router.get("/summary")
def roi_summary(location_id: Optional[int] = None, start: Optional[date] = None, end: Optional[date] = None,
                comparison_days: int = 30, current_user: User = Depends(require_feature("roi")),
                db: Session = Depends(get_db)):
    if location_id:
        get_location_or_404(db, current_user, location_id)
    end = end or date.today()
    start = start or end - timedelta(days=max(comparison_days, 1) - 1)
    if start > end:
        raise HTTPException(status_code=400, detail="start must be before end")
    return compute_roi(db, current_user, location_id, start, end)


@router.get("/monthly-breakdown")
def monthly_breakdown(location_id: Optional[int] = None, months: int = 6,
                      current_user: User = Depends(require_feature("roi")), db: Session = Depends(get_db)):
    if location_id:
        get_location_or_404(db, current_user, location_id)
    out = []
    first = date.today().replace(day=1)
    for i in range(min(max(months, 1), 24) - 1, -1, -1):
        y, m = first.year, first.month - i
        while m <= 0:
            m += 12
            y -= 1
        s = date(y, m, 1)
        e = (date(y + (m // 12), m % 12 + 1, 1) - timedelta(days=1))
        p = measure_period(db, current_user, location_id, s, min(e, date.today()))
        out.append({"month": s.strftime("%Y-%m"), "label": s.strftime("%b %Y"), **p})
        market = org_market(db, current_user.organization_id)
    return {"months": out, "fallback_cost_per_lb_usd": _fallback_per_lb(market), "currency": market_info(market)["currency"]}


def _month_range(month: str) -> tuple:
    try:
        y, m = (int(x) for x in month.split("-"))
        s = date(y, m, 1)
    except Exception:
        raise HTTPException(status_code=400, detail="month must look like 2026-10")
    e = date(y + (m // 12), m % 12 + 1, 1) - timedelta(days=1)
    return s, min(e, date.today())


def _fmt(v, currency="USD"):
    return "—" if v is None else format_money(v, currency)


@router.get("/report.csv")
def report_csv(month: str, location_id: Optional[int] = None,
               current_user: User = Depends(require_feature("roi_reports")), db: Session = Depends(get_db)):
    if location_id:
        get_location_or_404(db, current_user, location_id)
    s, e = _month_range(month)
    r = compute_roi(db, current_user, location_id, s, e)
    market = org_market(db, current_user.organization_id)
    cur = market_info(market)["currency"]
    to_kg = market == "IN"          # waste is stored in pounds; Indian reports show kilograms
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["FoodFlow AI monthly ROI report", month])
    w.writerow([])
    w.writerow(["Metric", "Current period", "Baseline"])
    for label, key in (("Start", "start"), ("End", "end"), ("Days", "days"), ("Waste records", "records"),
                       ("Waste (kg)" if to_kg else "Waste (lb)", "waste_lbs"), (f"Waste cost ({cur})", "waste_cost_usd"), (f"Sales ({cur})", "sales_usd"),
                       ("Share of waste cost from actual prices", "actual_cost_share")):
        cells = [r["period"].get(key), r["baseline"].get(key)]
        if key in ("start", "end"):
            cells = [fmt_day(v) for v in cells]
        if to_kg and key == "waste_lbs":
            cells = [None if v is None else round(v * KG_PER_LB, 2) for v in cells]
        w.writerow([label, *cells])
    w.writerow([])
    for label, key in ((f"Addressable waste (overproduction) {cur}", "addressable_waste_usd"),
                       (f"Estimated savings {cur}", "estimated_savings_usd"), (f"Verified savings {cur}", "verified_savings_usd"),
                       (f"Subscription cost {cur}", "subscription_cost_usd"), (f"Net benefit {cur}", "net_benefit_usd"),
                       ("ROI %", "roi_pct")):
        w.writerow([label, r[key]])
    w.writerow(["Savings method", r["savings_method"]])
    w.writerow(["Baseline source", r["baseline_source"]])
    for n in r["notes"]:
        w.writerow(["Note", n])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=foodflow_roi_{month}.csv"})


@router.get("/report.html", response_class=HTMLResponse)
def report_html(month: str, location_id: Optional[int] = None,
                current_user: User = Depends(require_feature("roi_reports")), db: Session = Depends(get_db)):
    """Printable report (use the browser's Print → Save as PDF)."""
    loc_name = get_location_or_404(db, current_user, location_id).name if location_id else "All locations"
    s, e = _month_range(month)
    r = compute_roi(db, current_user, location_id, s, e)
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    cur = market_info(org_market(db, current_user.organization_id))["currency"]

    def _f(v):
        return _fmt(v, cur)

    rows = "".join(f"<tr><td>{escape(l)}</td><td>{escape(v)}</td></tr>" for l, v in [
        ("Waste cost this month", _f(r["period"]["waste_cost_usd"])),
        ("Baseline waste cost", _f(r["baseline"]["waste_cost_usd"])),
        ("Addressable waste (overproduction)", _f(r["addressable_waste_usd"])),
        ("Estimated savings", _f(r["estimated_savings_usd"])),
        ("Verified savings", _f(r["verified_savings_usd"])),
        ("FoodFlow AI subscription", _f(r["subscription_cost_usd"])),
        ("Net benefit", _f(r["net_benefit_usd"])),
        ("ROI", "—" if r["roi_pct"] is None else f"{r['roi_pct']}%"),
    ])
    notes = "".join(f"<li>{escape(n)}</li>" for n in r["notes"])
    html = f"""<!doctype html><html><head><meta charset="utf-8"><title>FoodFlow AI ROI {escape(month)}</title>
<style>body{{font-family:Inter,Arial,sans-serif;color:#0f172a;max-width:720px;margin:40px auto;padding:0 16px}}
h1{{font-size:22px}} table{{width:100%;border-collapse:collapse;margin:16px 0}}
td{{border-bottom:1px solid #e2e8f0;padding:8px 4px}} td:last-child{{text-align:right;font-weight:700}}
.muted{{color:#64748b;font-size:13px}} .accent{{color:#ea580c}}</style></head><body>
<p class="accent"><strong>FoodFlow AI</strong> · Monthly ROI report</p>
<h1>{escape(org.name if org else '')} — {escape(loc_name)}</h1>
<p class="muted">{escape(fmt_day(r['period']['start']))} to {escape(fmt_day(r['period']['end']))} · baseline {escape(fmt_day(r['baseline']['start']))} to {escape(fmt_day(r['baseline']['end']))} ({escape(r['baseline_source'].replace('_', ' '))})</p>
<table>{rows}</table><ul class="muted">{notes}</ul>
<p class="muted">Generated by FoodFlow AI. Figures come from waste, sales and cost data recorded in your account.</p>
</body></html>"""
    return HTMLResponse(html)
