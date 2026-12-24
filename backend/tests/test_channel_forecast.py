"""Channel-specific forecasts reconciled to the total, adaptive backtest and the weekday-average baseline."""
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from app.ml import channel_forecast as cf
from tests.conftest import register
from tests.test_core import make_location


def test_reconcile_adds_up_to_total():
    d = date(2026, 12, 15)
    total = {(d, "burger"): 100.0, (d, "fries"): 50.0}
    rec = cf.reconcile(total, {"DINE_IN": {(d, "burger"): 30}, "PICKUP": {(d, "burger"): 10},
                               "DELIVERY_3PD": {(d, "burger"): 40}})
    assert rec[(d, "burger")] == {"DINE_IN": 37.5, "PICKUP": 12.5, "DELIVERY_3PD": 50.0}
    assert sum(rec[(d, "burger")].values()) == pytest.approx(100.0)
    assert (d, "fries") not in rec                     # no channel forecast -> falls back to the mix


def test_readiness_thresholds():
    today = date(2026, 12, 15)
    rows = [{"sale_date": today - timedelta(days=i), "menu_item_name": "Burger", "quantity": 10, "channel": "DINE_IN"}
            for i in range(50)]
    assert cf.readiness(pd.DataFrame(rows), today)["ready"] is True
    assert cf.readiness(pd.DataFrame(rows[:20]), today)["ready"] is False
    untagged = rows + [{**r, "channel": "ALL", "quantity": 30} for r in rows]
    r = cf.readiness(pd.DataFrame(untagged), today)
    assert r["ready"] is False and "order type" in r["reason"]


def test_shares_from_rows():
    d = date(2026, 12, 15)
    s = cf.shares_from_rows([(d, "Burger", "DINE_IN", 30), (d, "Burger", "DELIVERY_3PD", 10)], {})
    assert s[(d, "burger")] == {"DINE_IN": 0.75, "PICKUP": 0.0, "DELIVERY_3PD": 0.25}


def test_weekday_average_baseline_and_adaptive_backtest():
    from app.ml.item_forecast import forecast_location
    rng = np.random.default_rng(3)
    start = date(2026, 9, 1)
    rows = [{"sale_date": start + timedelta(days=i), "menu_item_name": "Soup", "daypart": "lunch",
             "quantity": max(0, round(rng.normal(50, 15))), "revenue": None} for i in range(24)]
    out = forecast_location(pd.DataFrame(rows), start + timedelta(days=24), 7)
    # 24 days: a model is tried (21+), with a 2-week backtest instead of 4
    assert out.method != "cold_start" and len(out.metrics["origins"]) == 2
    assert "weekday_average" in out.metrics


def _channel_store(client):
    from app.us_calendar import local_today
    org = register(client, "Channel Model Co")
    loc = make_location(client, org)
    h = org["headers"]
    today = local_today("America/Chicago")
    rng = np.random.default_rng(5)
    rows = []
    for i in range(84, 0, -1):
        d = today - timedelta(days=i)
        weekend = d.weekday() >= 5
        # Dine-in is a weekend business, delivery a weekday one: the split changes by day
        for ch, base in (("DINE_IN", 70 if weekend else 25), ("PICKUP", 10), ("DELIVERY_3PD", 15 if weekend else 45)):
            rows.append({"sale_date": d.isoformat(), "menu_item_name": "Burger", "channel": ch, "daypart": "all_day",
                         "quantity": float(max(1, round(rng.normal(base, base * 0.08)))), "revenue": None})
    for i in range(0, len(rows), 500):
        assert client.post("/sales/items", json={"location_id": loc["id"], "rows": rows[i:i + 500]}, headers=h).status_code == 200
    return org, loc, h, today


def test_channel_models_follow_each_channels_pattern(client):
    org, loc, h, today = _channel_store(client)
    r = client.post("/forecast/generate", json={"location_id": loc["id"], "horizon_days": 7}, headers=h)
    assert r.status_code == 200, r.text
    info = r.json()["channel_models"]
    assert info["ready"] is True and set(info["channels"]) == {"DINE_IN", "PICKUP", "DELIVERY_3PD"}
    assert info["reconciled_items"] == 1

    # Stored channel rows add up to the stored total for each day
    from app.database import SessionLocal
    from app.models.db_models import ItemForecast
    db = SessionLocal()
    rows = db.query(ItemForecast).filter(ItemForecast.location_id == loc["id"]).all()
    db.close()
    totals = {f.forecast_date: f.predicted_qty for f in rows if f.channel == "ALL"}
    by_day = {}
    for f in rows:
        if f.channel != "ALL":
            by_day[f.forecast_date] = by_day.get(f.forecast_date, 0.0) + f.predicted_qty
    assert by_day and all(abs(by_day[d] - totals[d]) < 0.05 for d in by_day)

    dlv = client.get(f"/forecast?location_id={loc['id']}&channel=DELIVERY_3PD", headers=h).json()
    assert dlv["channel_models_available"] and all(x["channel_source"] == "model" for x in dlv["forecasts"])
    share = {date.fromisoformat(x["date"]).weekday(): x["channel_share"] for x in dlv["forecasts"]}
    weekday = [v for k, v in share.items() if k < 5]
    weekend = [v for k, v in share.items() if k >= 5]
    assert min(weekday) > 0.45 and max(weekend) < 0.25          # mix allocation would give one share for all days

    # Prep, accuracy and the total view still use totals only (no double counting)
    tot = client.get(f"/forecast?location_id={loc['id']}", headers=h).json()
    assert len(tot["forecasts"]) == len(totals)
    tomorrow = (today + timedelta(days=1)).isoformat()
    assert client.post("/prep/plan/generate", json={"location_id": loc["id"], "prep_date": tomorrow}, headers=h).status_code == 200
    plan = client.get(f"/prep/plan?location_id={loc['id']}&prep_date={tomorrow}", headers=h).json()
    assert len(plan["tasks"]) == 1
    store = client.get(f"/hq/store/{loc['id']}?channel=DINE_IN", headers=h).json()
    assert store["channel_available"] is True


def test_analog_suggestions_rank_similar_stores(client):
    org = register(client, "Analog Rank Co")
    h = org["headers"]
    new = client.post(f"/organizations/{org['org_id']}/locations", json={"name": "New Austin", "city": "Austin",
                      "state": "TX", "zip_code": "78701", "avg_daily_meals": 160}, headers=h).json()
    twin = client.post(f"/organizations/{org['org_id']}/locations", json={"name": "Austin North", "city": "Austin",
                       "state": "TX", "zip_code": "78758", "avg_daily_meals": 200}, headers=h).json()
    far = client.post(f"/organizations/{org['org_id']}/locations", json={"name": "Miami", "city": "Miami",
                      "state": "FL", "zip_code": "33101", "avg_daily_meals": 400}, headers=h).json()
    menu = lambda loc, dishes: client.post("/menu/", json={"name": "M", "location_id": loc["id"], "items": [
        {"dish_name": d, "serving_size": 5, "selling_price": 10, "cost_per_serving": 3} for d in dishes]}, headers=h)
    menu(new, ["Burger", "Fries", "Shake"]); menu(twin, ["Burger", "Fries", "Shake", "Salad"]); menu(far, ["Taco", "Burger"])
    d0 = date.today() - timedelta(days=40)
    for loc in (twin, far):
        rows = [{"sale_date": (d0 + timedelta(days=i)).isoformat(), "menu_item_name": "Burger", "quantity": 30}
                for i in range(30)]
        client.post("/sales/items", json={"location_id": loc["id"], "rows": rows}, headers=h)
    s = client.get(f"/forecast/analog-suggestions?location_id={new['id']}", headers=h).json()["suggestions"]
    assert [x["name"] for x in s] == ["Austin North", "Miami"]
    top = s[0]
    assert top["menu_overlap"] == 0.75 and "same city" in top["reasons"] and top["suggested_scale"] == 0.8


def test_channel_models_wait_for_enough_tagged_data(client):
    org = register(client, "Few Tags Co")
    loc = make_location(client, org)
    h = org["headers"]
    from app.us_calendar import local_today
    today = local_today("America/Chicago")
    rows = [{"sale_date": (today - timedelta(days=i)).isoformat(), "menu_item_name": "Burger", "quantity": 40.0,
             "channel": "ALL", "daypart": "all_day"} for i in range(60, 0, -1)]
    client.post("/sales/items", json={"location_id": loc["id"], "rows": rows}, headers=h)
    info = client.post("/forecast/generate", json={"location_id": loc["id"], "horizon_days": 7}, headers=h).json()["channel_models"]
    assert info["ready"] is False and "channel mix" in info["reason"]
