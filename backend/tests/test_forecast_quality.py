"""Forecast quality: cost-based service levels, reliability, missing data, closures, feedback, drift, scheduler."""
from datetime import date, timedelta

import numpy as np
import pytest

from app.ml import forecast_quality as fq
from tests.conftest import register
from tests.test_core import make_location
from tests.test_forecast_prep import _post_sales, _synthetic_sales


# ---- Pure functions -------------------------------------------------------------

def test_service_level_balances_shortage_and_waste():
    # $10 profit lost per serving short, $2.50 thrown away per serving over -> prep at the 80% level
    s = fq.service_level(10.0, 2.5, 24)
    assert s["alpha"] == 0.8 and s["keeps_overnight"] is False and s["overage_cost"] == 2.5
    # Food that keeps to tomorrow: a leftover only loses a quarter of its cost -> higher level
    keeps = fq.service_level(10.0, 2.5, 48)
    assert keeps["overage_cost"] == 0.62 and keeps["alpha"] > s["alpha"]
    # Low-margin perishable: prep below the median, but never under the floor
    low = fq.service_level(1.0, 5.0, 12)
    assert low["raw"] < 0.4 and low["alpha"] == fq.ALPHA_MIN
    assert fq.service_level(15.0, 0.1, 24)["alpha"] == fq.ALPHA_MAX
    assert fq.service_level(None, 2.0, 24) is None and fq.service_level(-1, 2.0, 24) is None


def test_reliability_levels():
    good = fq.reliability(120, 0.12, 90, 120, 100, 0, 0, "xgboost")
    assert good["level"] == "high" and good["reasons"] == []
    new = fq.reliability(9, None, None, None, 40, 0, 0, "cold_start")
    assert new["level"] == "low" and any("9 days" in r for r in new["reasons"])
    gaps = fq.reliability(120, 0.35, 50, 200, 100, 4, 3, "xgboost")
    assert gaps["level"] in ("medium", "low") and len(gaps["reasons"]) == 4


def test_missing_open_days_ignores_closed_weekdays_and_closures():
    last = date(2026, 12, 13)                                     # a Sunday
    days = [last - timedelta(days=i) for i in range(14)]
    have = [d for d in days if d not in (date(2026, 12, 9), date(2026, 12, 10), date(2026, 12, 7))]
    # 7 Dec is a Monday (closed weekday), 10 Dec has a closure entered, 9 Dec is really missing
    assert fq.missing_open_days(have, {0}, [date(2026, 12, 10)]) == [date(2026, 12, 9)]


def test_drift_assessment():
    a = [100.0] * 20
    assert fq.drift_assessment(a[:4], a[:4], 3, 0.1)["status"] == "insufficient"
    ok = fq.drift_assessment(a, [105.0] * 20, 10, 0.08)
    assert ok["status"] == "ok" and ok["recent_wape"] == 0.05
    worse = fq.drift_assessment(a, [100.0 + (30 if i % 2 else -30) for i in range(20)], 10, 0.1)
    assert worse["status"] == "drift" and "slipped" in worse["message"]
    high = fq.drift_assessment(a, [120.0] * 20, 10, 0.25)
    assert high["status"] == "drift" and "too high" in high["message"]


# ---- Forecast engine ------------------------------------------------------------

def test_service_level_and_reliability_in_forecast():
    from app.ml.item_forecast import ForecastContext, forecast_location
    df = _synthetic_sales(days=120, closed_monday=False)
    last = df["sale_date"].max()
    base = forecast_location(df, last + timedelta(days=1), 7)
    assert base.method in ("xgboost", "seasonal_naive", "weekday_average")
    hi = forecast_location(df, last + timedelta(days=1), 7, ForecastContext(
        service_levels={"fries": {"alpha": 0.9, "raw": 0.95, "shortage_cost": 6.0, "overage_cost": 0.3,
                                  "keeps_overnight": False}}))
    f0 = next(i for i in base.items if i.item == "Fries")
    f1 = next(i for i in hi.items if i.item == "Fries")
    assert f1.quantile_alpha == 0.9 and sum(f1.predicted) > sum(f0.predicted)
    ex = f1.explanations[0]
    assert any("90% demand level" in d for d in ex["drivers"])
    assert ex["reliability"]["level"] in ("high", "medium", "low") and "warnings" in ex
    assert hi.metrics["service_levels_used"] == 1


def test_closures_excluded_and_forecast_zero():
    from app.ml.item_forecast import ForecastContext, forecast_location
    df = _synthetic_sales(days=90, closed_monday=False)
    last = df["sale_date"].max()
    past_closed = last - timedelta(days=3)
    future_closed = last + timedelta(days=2)
    out = forecast_location(df, last + timedelta(days=1), 7, ForecastContext(
        closures={past_closed: "Power cut", future_closed: "Staff holiday"}))
    fries = next(i for i in out.items if i.item == "Fries")
    i = fries.dates.index(future_closed)
    assert fries.predicted[i] == 0 and "Staff holiday" in fries.explanations[i]["note"]
    dq = out.metrics["data_quality"]
    assert dq["closures_excluded"] == 1 and dq["future_closures"] == [future_closed.isoformat()]
    assert past_closed.isoformat() not in dq["missing_recent_days"]      # a closure isn't "missing data"


def test_missing_days_warn_on_forecast():
    from app.ml.item_forecast import forecast_location
    df = _synthetic_sales(days=90, closed_monday=False)
    last = df["sale_date"].max()
    gap = {last - timedelta(days=2), last - timedelta(days=4)}
    df = df[~df["sale_date"].isin(gap)]
    out = forecast_location(df, last + timedelta(days=1), 3)
    assert sorted(out.metrics["data_quality"]["missing_recent_days"]) == sorted(d.isoformat() for d in gap)
    assert any("No sales recorded on 2 recent open days" in w for w in out.items[0].explanations[0]["warnings"])


# ---- API ------------------------------------------------------------------------

def _store_with_history(client, name):
    from app.us_calendar import local_today
    org = register(client, name)
    loc = make_location(client, org)
    h = org["headers"]
    assert client.post("/menu/", json={"name": "Main", "location_id": loc["id"], "items": [
        {"dish_name": "Chicken Burger", "serving_size": 6, "selling_price": 12.0, "cost_per_serving": 3.0},
        {"dish_name": "Fries", "serving_size": 5, "selling_price": 4.0, "cost_per_serving": 0.8},
    ]}, headers=h).status_code == 200
    today = local_today("America/Chicago")
    _post_sales(client, org, loc["id"], _synthetic_sales(days=90, start=today - timedelta(days=90), closed_monday=False))
    return org, loc, h, today


def test_closure_feedback_and_drift_endpoints(client, org_b):
    org, loc, h, today = _store_with_history(client, "Quality Co")
    closed = today + timedelta(days=2)
    c = client.post("/forecast/closures", json={"location_id": loc["id"], "start_date": closed.isoformat(),
                                                "reason": "Staff holiday"}, headers=h)
    assert c.status_code == 200 and c.json()["days"] == 1
    assert client.post("/forecast/closures", json={"location_id": loc["id"], "start_date": closed.isoformat(),
                                                   "end_date": (closed - timedelta(days=1)).isoformat()},
                       headers=h).status_code == 400
    assert client.post("/forecast/closures", json={"location_id": loc["id"], "start_date": closed.isoformat()},
                       headers=org_b["headers"]).status_code == 404
    r = client.post("/forecast/generate", json={"location_id": loc["id"], "horizon_days": 7}, headers=h)
    assert r.status_code == 200, r.text
    body = r.json()
    burger = next(i for i in body["items"] if i["menu_item_name"] == "Chicken Burger")
    day = next(d for d in burger["days"] if d["date"] == closed.isoformat())
    assert day["predicted_qty"] == 0 and "Staff holiday" in day["explanation"]["note"]
    other = next(d for d in burger["days"] if d["date"] != closed.isoformat())
    assert other["explanation"]["reliability"]["level"] in ("high", "medium", "low")
    # Costs known: sales were at $9, food cost $3, 2.9% card fee -> contribution 5.74, leftover 3.00
    # -> prep at 5.74 / 8.74 = the 66% demand level
    assert burger["quantile_alpha"] == pytest.approx(0.657, abs=0.005)
    assert any("demand level" in x for x in other["explanation"]["drivers"])

    # Manager feedback: one verdict per person, dish and day (a second tap updates it)
    fb = {"location_id": loc["id"], "forecast_date": other["date"], "menu_item_name": "Chicken Burger",
          "verdict": "too_high", "reason": "weather"}
    assert client.post("/forecast/feedback", json=fb, headers=h).json()["updated"] is False
    again = client.post("/forecast/feedback", json={**fb, "verdict": "too_low"}, headers=h).json()
    assert again["updated"] is True and again["forecast_qty"] is not None
    assert client.post("/forecast/feedback", json={**fb, "verdict": "meh"}, headers=h).status_code == 422
    lst = client.get(f"/forecast/feedback?location_id={loc['id']}", headers=h).json()
    assert lst["summary"]["chicken burger"] == {"too_low": 1} and len(lst["entries"]) == 1
    fc = client.get(f"/forecast?location_id={loc['id']}", headers=h).json()
    assert fc["feedback_summary"]["chicken burger"] == {"too_low": 1}
    assert fc["drift"]["status"] == "insufficient" and fc["data_quality"] is not None

    # Closures list and delete
    cl = client.get(f"/forecast/closures?location_id={loc['id']}", headers=h).json()
    assert len(cl) == 1
    assert client.delete(f"/forecast/closures/{cl[0]['id']}", headers=org_b["headers"]).status_code == 404
    assert client.delete(f"/forecast/closures/{cl[0]['id']}", headers=h).status_code == 200


def test_drift_detected_from_stored_forecasts(client):
    org, loc, h, today = _store_with_history(client, "Drift Co")
    assert client.post("/forecast/generate", json={"location_id": loc["id"], "horizon_days": 7}, headers=h).status_code == 200
    from app.database import SessionLocal
    from app.models.db_models import ForecastRun, ItemForecast
    db = SessionLocal()
    run = db.query(ForecastRun).filter(ForecastRun.location_id == loc["id"]).first()
    # Past 10 days: forecasts that ran 60% too high
    from sqlalchemy import func
    for i in range(1, 11):
        d = today - timedelta(days=i)
        for name in ("Chicken Burger", "Fries"):
            from app.models.db_models import ItemSale
            sold = db.query(func.sum(ItemSale.quantity)).filter(ItemSale.location_id == loc["id"], ItemSale.sale_date == d,
                                                                ItemSale.menu_item_name == name).scalar() or 0
            db.add(ItemForecast(organization_id=org["org_id"], location_id=loc["id"], forecast_run_id=run.id,
                                forecast_date=d, menu_item_name=name, predicted_qty=float(sold) * 1.6))
    db.commit()
    db.close()
    d = client.get(f"/forecast/drift?location_id={loc['id']}", headers=h).json()
    assert d["status"] == "drift" and d["recent_bias"] == pytest.approx(0.6, abs=0.01) and "too high" in d["message"]
    actions = client.get(f"/hq/store/{loc['id']}", headers=h).json()["actions"]
    assert any(a["type"] == "forecast" and "slipped" in a["message"] for a in actions)


def test_scheduler_picks_due_stores(client, monkeypatch):
    from datetime import datetime, timezone
    from app import scheduler
    from app.config import settings
    from app.database import SessionLocal
    org, loc, h, today = _store_with_history(client, "Sched Co")
    monkeypatch.setattr(settings, "AUTO_FORECAST_HOURS", 24)
    db = SessionLocal()
    now = datetime.now(timezone.utc)
    due = {l: r for _, l, _, r in scheduler.due_locations(db, now)}
    assert due.get(loc["id"]) == "first forecast"
    db.close()
    assert scheduler.run_once() >= 1
    db = SessionLocal()
    assert loc["id"] not in {l for _, l, _, _ in scheduler.due_locations(db, now)}           # just forecast
    later = {l: r for _, l, _, r in scheduler.due_locations(db, now + timedelta(hours=25))}
    assert later.get(loc["id"]) == "scheduled"
    db.close()
    fc = client.get(f"/forecast?location_id={loc['id']}", headers=h).json()
    assert fc["latest_run"] and fc["forecasts"]
