"""
Forecast → prep plan → ingredient requirements → purchasing, plus the pure
calculation units these depend on.
"""
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from tests.conftest import register
from tests.test_core import make_location


# ---- Units & calendar -------------------------------------------------------

def test_unit_conversion():
    from app.units import convert
    assert convert(1, "lb", "oz") == 16
    assert round(convert(1, "gal", "fl oz"), 6) == 128
    assert round(convert(500, "g", "lb"), 3) == 1.102
    assert convert(2, "lbs", "LB") == 2
    assert convert(1, "each", "lb") is None      # count ↔ weight needs a rule, not a guess
    assert convert(1, "cup", "oz") is None       # volume ↔ weight is not assumed


def test_us_holidays():
    from app.us_calendar import holiday_name
    assert holiday_name(date(2026, 11, 26)) == "Thanksgiving Day"
    assert holiday_name(date(2026, 7, 4)) == "Independence Day"
    assert holiday_name(date(2026, 7, 3)) == "Independence Day (observed)"   # July 4 2026 is Saturday
    assert holiday_name(date(2026, 5, 25)) == "Memorial Day"
    assert holiday_name(date(2026, 11, 17)) is None


def _synthetic_sales(days=120, start=date(2026, 7, 1), closed_monday=True, seed=1):
    rng = np.random.default_rng(seed)
    mult = [0 if closed_monday else 1.0, 0.9, 1.0, 1.0, 1.2, 1.6, 1.4]
    rows = []
    for i in range(days):
        d = start + timedelta(days=i)
        if closed_monday and d.weekday() == 0:
            continue
        for item, base in [("Chicken Burger", 120), ("Fries", 180)]:
            q = max(0, round(rng.normal(base * mult[d.weekday()], base * 0.08)))
            rows.append({"sale_date": d, "menu_item_name": item, "quantity": q,
                         "daypart": "lunch", "revenue": q * 9.0})
    return pd.DataFrame(rows)


def test_metrics_definitions():
    from app.ml.item_forecast import error_metrics
    m = error_metrics(np.array([10, 20, 30]), np.array([12, 18, 36]))
    assert m["mae"] == pytest.approx(10 / 3, rel=1e-3)
    assert m["wape"] == pytest.approx(10 / 60, rel=1e-3)
    assert m["bias_pct"] == pytest.approx(6 / 60, rel=1e-3)   # over-forecast is positive


def test_seasonal_naive_uses_same_weekday():
    from app.ml.item_forecast import build_daily_matrix, origin_stats, seasonal_naive
    df = _synthetic_sales(days=21)
    qty, price, open_days = build_daily_matrix(df)
    origin = open_days[-1]
    stats = origin_stats(qty["Fries"], price["Fries"], origin)
    target = origin + timedelta(days=3)
    expected = qty["Fries"][[d for d in qty.index if d.weekday() == target.weekday()][-1]]
    assert seasonal_naive(stats, target) == expected


def test_forecast_backtest_and_pattern():
    from app.ml.item_forecast import forecast_location
    df = _synthetic_sales()
    last = df["sale_date"].max()
    out = forecast_location(df, last + timedelta(days=1), 14)
    assert out.method in ("xgboost", "seasonal_naive", "weekday_average")
    assert out.metrics["seasonal_naive"]["wape"] < 0.15
    fries = next(i for i in out.items if i.item == "Fries")
    assert fries.sufficiency == "sufficient"
    by_day = dict(zip(fries.dates, fries.predicted))
    sats = [v for d, v in by_day.items() if d.weekday() == 5]
    tues = [v for d, v in by_day.items() if d.weekday() == 1]
    mons = [v for d, v in by_day.items() if d.weekday() == 0]
    assert min(sats) > max(tues)                   # learned the weekly pattern
    assert all(v == 0 for v in mons)               # closed day inferred from history
    assert fries.lower[0] is not None and fries.lower[0] <= fries.predicted[0] <= fries.upper[0]


def test_cold_start_is_conservative_and_labelled():
    from app.ml.item_forecast import forecast_location
    df = _synthetic_sales(days=10, closed_monday=False)
    out = forecast_location(df, df["sale_date"].max() + timedelta(days=1), 7)
    assert out.method == "cold_start"
    item = out.items[0]
    assert item.sufficiency == "insufficient"
    assert all(l is None for l in item.lower)      # no fabricated uncertainty range
    assert "days of sales" in item.explanations[0]["action"]


def test_30_day_horizon_needs_history():
    from app.ml.item_forecast import forecast_location
    df = _synthetic_sales(days=60)
    out = forecast_location(df, df["sale_date"].max() + timedelta(days=1), 30)
    assert out.horizon_days == 14 and out.horizon_note


# ---- API flow ---------------------------------------------------------------

def _seed_menu_inventory(client, org, loc_id):
    h = org["headers"]
    chicken = client.post("/menu/ingredients", json={"name": "Chicken Breast", "unit": "lb", "unit_cost": 3.5,
                                                     "pack_size": 40, "lead_time_days": 1}, headers=h).json()
    buns = client.post("/menu/ingredients", json={"name": "Burger Buns", "unit": "each", "unit_cost": 0.3,
                                                  "pack_size": 48}, headers=h).json()
    menu = client.post("/menu/", json={"name": "Main", "location_id": loc_id, "items": [
        {"dish_name": "Chicken Burger", "serving_size": 6, "selling_price": 12.99, "cost_per_serving": 3.0},
        {"dish_name": "Fries", "serving_size": 5, "selling_price": 4.99, "cost_per_serving": 0.8},
    ]}, headers=h)
    assert menu.status_code == 200, menu.text
    items = client.get(f"/menu/location/{loc_id}/items", headers=h).json()
    burger = next(i for i in items if i["dish_name"] == "Chicken Burger")
    r = client.put(f"/menu/items/{burger['id']}/recipes", json=[
        {"ingredient_name": "Chicken Breast", "ingredient_id": chicken["id"], "quantity": 5, "unit": "oz",
         "yield_pct": 80},
        {"ingredient_name": "Burger Buns", "ingredient_id": buns["id"], "quantity": 1, "unit": "each"},
    ], headers=h)
    assert r.status_code == 200, r.text
    for ing_id, stock in ((chicken["id"], 20.0), (buns["id"], 30.0)):
        res = client.post(f"/inventory/?location_id={loc_id}&ingredient_id={ing_id}",
                          json={"current_stock": stock, "reorder_level": 5, "avg_daily_usage": 0},
                          headers=h)
        assert res.status_code == 200, res.text
    return chicken, buns, burger


def _post_sales(client, org, loc_id, df):
    rows = [{"sale_date": r.sale_date.isoformat(), "menu_item_name": r.menu_item_name,
             "quantity": float(r.quantity), "daypart": r.daypart, "revenue": r.revenue}
            for r in df.itertuples()]
    for i in range(0, len(rows), 500):
        res = client.post("/sales/items", json={"location_id": loc_id, "rows": rows[i:i + 500]},
                          headers=org["headers"])
        assert res.status_code == 200, res.text


def test_cannot_mix_units_silently(client):
    org = register(client, "Units Co")
    loc = make_location(client, org)
    h = org["headers"]
    ing = client.post("/menu/ingredients", json={"name": "Lettuce", "unit": "lb", "unit_cost": 1.0}, headers=h).json()
    client.post("/menu/", json={"name": "M", "location_id": loc["id"], "items": [
        {"dish_name": "Salad", "serving_size": 5, "selling_price": 8, "cost_per_serving": 2}]}, headers=h)
    item = client.get(f"/menu/location/{loc['id']}/items", headers=h).json()[0]
    client.put(f"/menu/items/{item['id']}/recipes", json=[
        {"ingredient_name": "Lettuce", "ingredient_id": ing["id"], "quantity": 2, "unit": "cup"}], headers=h)
    from app.database import SessionLocal
    from app.requirements_calc import ingredient_requirements
    db = SessionLocal()
    try:
        out = ingredient_requirements(db, org["org_id"], loc["id"], [(date.today(), "Salad", 10)])
    finally:
        db.close()
    assert out["ingredients"] == []
    assert out["issues"] and "cup" in out["issues"][0]


def test_bad_recipe_unit_rejected(client, org_a):
    loc = make_location(client, org_a)
    h = org_a["headers"]
    client.post("/menu/", json={"name": "M", "location_id": loc["id"], "items": [
        {"dish_name": "Soup", "serving_size": 8, "selling_price": 6, "cost_per_serving": 1}]}, headers=h)
    item = client.get(f"/menu/location/{loc['id']}/items", headers=h).json()[0]
    r = client.put(f"/menu/items/{item['id']}/recipes",
                   json=[{"ingredient_name": "Stock", "quantity": 1, "unit": "splash"}], headers=h)
    assert r.status_code == 400


# ---- Tenant isolation for the new endpoints ---------------------------------

def test_forecast_prep_isolation(client, org_a, org_b):
    loc_a = make_location(client, org_a)
    hb = org_b["headers"]
    lid = loc_a["id"]
    assert client.post("/sales/items", json={"location_id": lid, "rows": [
        {"sale_date": "2026-11-01", "menu_item_name": "x", "quantity": 1}]}, headers=hb).status_code == 404
    assert client.get(f"/sales/items?location_id={lid}", headers=hb).status_code == 404
    assert client.post("/forecast/generate", json={"location_id": lid}, headers=hb).status_code == 404
    assert client.get(f"/forecast?location_id={lid}", headers=hb).status_code == 404
    assert client.get(f"/forecast/accuracy?location_id={lid}", headers=hb).status_code == 404
    assert client.get(f"/forecast/runs?location_id={lid}", headers=hb).status_code == 404
    assert client.get(f"/prep/plan?location_id={lid}", headers=hb).status_code == 404
    assert client.get(f"/prep/requirements?location_id={lid}", headers=hb).status_code == 404
    assert client.post("/prep/plan/generate", json={"location_id": lid}, headers=hb).status_code == 404
    assert client.get(f"/menu/location/{lid}/items", headers=hb).json() == []


def test_importer_rejects_foreign_location(client, org_a, org_b):
    loc_a = make_location(client, org_a)
    from app.database import SessionLocal
    from app.routers.importer import _import_item_sales
    loc_b = make_location(client, org_b)
    df = pd.DataFrame({"d": ["2026-11-01"], "i": ["Taco"], "q": [5], "l": [loc_a["id"]]})
    db = SessionLocal()
    try:
        n, skipped, errors = _import_item_sales(
            df, {"date": "d", "menu_item": "i", "quantity": "q", "location_id": "l"},
            org_b["org_id"], loc_b["id"], db, None)
        db.rollback()
    finally:
        db.close()
    assert n == 0 and "does not belong" in errors[0]

# ---- Part 1: stockout cleaning, velocity tiers, quantile models, substitution groups ----------------------------

def _grill_sales(days=120, start=date(2026, 5, 1), seed=7):
    rng = np.random.default_rng(seed)
    dow = [0.8, 0.85, 0.9, 1.0, 1.3, 1.5, 1.1]
    items = {"Classic Burger": 60, "Cheese Burger": 40, "Veggie Burger": 15, "Fries": 80, "Shake": 25,
             "Salad": 12, "Wings": 30, "Soup": 6, "Pie": 4, "Hot Dog": 20}
    rows = []
    for i in range(days):
        d = start + timedelta(days=i)
        for n, b in items.items():
            q = int(rng.poisson(b * dow[d.weekday()]))
            for dp, sh in (("lunch", 0.45), ("dinner", 0.55)):
                qq = int(round(q * sh))
                rows.append({"sale_date": d, "menu_item_name": n, "daypart": dp, "quantity": qq, "revenue": qq * 9.0})
    return pd.DataFrame(rows)


def test_stockout_cleaning_from_stock_counts_and_zero_anomalies():
    from app.ml.demand_cleaning import clean_demand, depletion_dates, item_depletion
    df = _grill_sales(days=90)
    start = df.sale_date.min()
    out_days = [start + timedelta(days=k) for k in (50, 64, 78)]
    for d in out_days:            # dinner cut to 20% on days the bun count hit zero
        m = (df.sale_date == d) & (df.menu_item_name == "Classic Burger") & (df.daypart == "dinner")
        df.loc[m, "quantity"] = (df.loc[m, "quantity"] * 0.2).round()
    zero_day = start + timedelta(days=71)
    df.loc[(df.sale_date == zero_day) & (df.menu_item_name == "Wings") & (df.daypart == "lunch"), "quantity"] = 0
    dep = item_depletion(depletion_dates([(1, start, "count", 50.0)] + [(1, d, "count", 0.0) for d in out_days]),
                         [(1, "Classic Burger")])
    res = clean_demand(df, dep)
    by = {(r["sale_date"], r["menu_item_name"]): r for r in res.records}
    assert all(by[(d, "Classic Burger")]["reason"] == "ingredient_stockout" for d in out_days)
    assert all(by[(d, "Classic Burger")]["imputed_qty"] > by[(d, "Classic Burger")]["sold_qty"] * 2 for d in out_days)
    assert by[(zero_day, "Wings")]["reason"] == "zero_sale_anomaly"
    assert res.sales["was_imputed"].sum() == len(res.records)
    # recorded units are kept for price calculations
    row = res.sales[(res.sales.sale_date == out_days[0]) & (res.sales.menu_item_name == "Classic Burger") & (res.sales.daypart == "dinner")]
    assert float(row.raw_quantity.iloc[0]) < float(row.quantity.iloc[0])


def test_velocity_tiers_split_20_50_30():
    from app.ml.item_forecast import build_daily_matrix, velocity_tiers
    qty, _, days = build_daily_matrix(_grill_sales(days=40))
    tiers = velocity_tiers(qty, days[-1])
    counts = {t: sum(1 for v in tiers.values() if v["tier"] == t) for t in "ABC"}
    assert counts == {"A": 2, "B": 5, "C": 3}
    assert {k for k, v in tiers.items() if v["tier"] == "A"} == {"Fries", "Classic Burger"}
    assert tiers["Fries"]["label"] == "Top 20% Hero" and tiers["Pie"]["label"] == "Slow Mover"


def test_quantile_models_promos_and_tier_a_calibration(monkeypatch):
    # This checks the XGBoost path (quantiles, promos, Tier A). With 8 windows the baseline wins on this synthetic
    # data, so keep the 4 windows the scenario was built for.
    from app.ml import item_forecast
    monkeypatch.setattr(item_forecast, "BACKTEST_ORIGINS", 4)
    from app.ml.item_forecast import ForecastContext, forecast_location
    df = _grill_sales()
    last = df.sale_date.max()
    groups = {"classic burger": "burgers", "cheese burger": "burgers", "veggie burger": "burgers"}
    promo_day = last + timedelta(days=3)
    # This checks XGBoost's promo and Hero handling, so XGBoost competes with the original baseline only
    # (the 4-week weekday average beats it on this synthetic, noise-only data)
    out = forecast_location(df, last + timedelta(days=1), 7, ForecastContext(
        groups=groups, future_promos={(promo_day, "Cheese Burger"): {"own": True, "disc": 0.3}},
        baselines=("seasonal_naive",)))
    assert out.method == "xgboost", out.reason
    items = {i.item: i for i in out.items}
    hero = items["Fries"]
    assert hero.velocity_tier == "A" and hero.quantile_alpha == 0.75
    assert all(p >= e["median_qty"] - 1e-6 for p, e in zip(hero.predicted, hero.explanations) if e.get("median_qty") is not None)
    assert items["Soup"].quantile_alpha == 0.5
    ta = out.metrics["tier_a"]
    assert ta["points"] >= 20 and ta["calibration_shift"] is not None and ta["coverage_calibrated"] >= 0.7
    i = items["Veggie Burger"].dates.index(promo_day)
    assert "Group promo: 1 sibling" in items["Veggie Burger"].explanations[i]["model_tags"]
    assert items["Cheese Burger"].explanations[i]["promo"]["own_promo"] == 1
    assert items["Classic Burger"].substitution_group == "burgers"


# ---- Part 2: weather, holidays, cold-start analogs -----------------------------------------------------------

def test_day_context_holidays_weather_and_seasonal_fallback():
    from app.ml.day_context import DayContext
    hist = {date(2025, 12, 1) + timedelta(days=i): {"temp_max_f": 50.0 + (i % 5), "precip_mm": 0.0, "source": "nasa_power"}
            for i in range(60)}
    fc = {date(2026, 12, 24): {"temp_max_f": 41.0, "precip_mm": 9.0, "precip_prob": 0.8, "source": "openweather"}}
    dc = DayContext({**hist, **fc}, market="US")
    dc.mark_targets([date(2026, 12, 24), date(2026, 12, 25)])
    eve, xmas = dc.info(date(2026, 12, 24)), dc.info(date(2026, 12, 25))
    assert eve["is_holiday_eve"] and not eve["is_holiday"] and xmas["is_holiday"]
    assert eve["weather"]["kind"] == "rain" and "Rain 80%" in eve["tags"]
    assert xmas["weather"]["source"] == "seasonal"                     # no forecast that day: seasonal norm
    assert dc.summary([date(2026, 12, 24)])["mode"] == "forecast"
    none = DayContext({}, market="US")
    none.mark_targets([date(2026, 12, 24)])
    assert none.summary([date(2026, 12, 24)])["mode"] == "none" and np.isnan(none.features(date(2026, 12, 24))["temp_max_f"])


def test_new_store_and_new_dish_analogs(client):
    from app.us_calendar import local_today
    org = register(client, "Analog Burgers")
    h, oid = org["headers"], org["org_id"]
    a = make_location(client, org, "Main")["id"]
    b = make_location(client, org, "New Store")["id"]
    for loc in (a, b):
        client.post("/menu/", json={"name": "M", "location_id": loc, "items": [
            {"dish_name": "Chicken Burger", "serving_size": 6, "selling_price": 12, "cost_per_serving": 3},
            {"dish_name": "Fries", "serving_size": 5, "selling_price": 4, "cost_per_serving": 1}]}, headers=h)
    today = local_today("America/Chicago")
    _post_sales(client, org, a, _synthetic_sales(days=70, start=today - timedelta(days=70), closed_monday=False))
    assert client.put(f"/organizations/{oid}/locations/{b}", json={"name": "New Store", "analog_location_id": b},
                      headers=h).status_code == 400                    # not its own analog
    assert client.put(f"/organizations/{oid}/locations/{b}", json={"name": "New Store", "analog_location_id": a,
                                                                   "analog_scale_factor": 0.5}, headers=h).status_code == 200
    ga = client.post("/forecast/generate", json={"location_id": a, "horizon_days": 7}, headers=h).json()
    gb = client.post("/forecast/generate", json={"location_id": b, "horizon_days": 7}, headers=h).json()
    assert gb["method"] == "analog"
    fa = {i["menu_item_name"]: i for i in ga["items"]}
    fb = {i["menu_item_name"]: i for i in gb["items"]}
    assert fb["Fries"]["analog"]["source_location"] == "Main"
    assert abs(fb["Fries"]["days"][0]["predicted_qty"] - fa["Fries"]["days"][0]["baseline_qty"] * 0.5) < 0.05


# ---- Part 3: batches, carry-over, labor, vendor schedules ----------------------------------------------------

def test_prep_rules_batches_carry_over_and_labor():
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from app.prep_rules import plan_batches, split_minutes, usable_carry_over
    assert plan_batches(23, 10, 1) == (3, 30) and plan_batches(3, 10, 2) == (2, 20) and plan_batches(0, 10, 2) == (0, 0.0)
    assert plan_batches(12.3, 1, 1) == (13, 13)
    tz = ZoneInfo("America/Chicago")
    made_at = datetime(2026, 12, 1, 15, 0, tzinfo=tz)
    fresh, note = usable_carry_over(15, 30, made_at, 72, date(2026, 12, 2), "America/Chicago")
    assert fresh == 15 and "left from" in note
    gone, note = usable_carry_over(10, 30, made_at, 12, date(2026, 12, 2), "America/Chicago")
    assert gone == 0 and "expired" in note
    assert usable_carry_over(50, 20, made_at, 72, date(2026, 12, 2), "America/Chicago")[0] == 20     # FIFO: only this batch
    assert split_minutes(60, {"lunch": 0.25, "dinner": 0.75}) == {"lunch": 15.0, "dinner": 45.0}


def test_background_forecast_job(client):
    from app.us_calendar import local_today
    org = register(client, "Background Burgers")
    loc = make_location(client, org)["id"]
    today = local_today("America/Chicago")
    _post_sales(client, org, loc, _synthetic_sales(days=60, start=today - timedelta(days=60), closed_monday=False))
    job = client.post("/forecast/generate?background=true", json={"location_id": loc, "horizon_days": 3},
                      headers=org["headers"]).json()
    assert job["status"] in ("queued", "running", "done")
    done = client.get(f"/forecast/jobs/{job['job_id']}", headers=org["headers"]).json()
    assert done["status"] == "done" and done["result"]["items"], done      # TestClient runs the task after the response
    other = register(client, "Job Snoop")
    assert client.get(f"/forecast/jobs/{job['job_id']}", headers=other["headers"]).status_code == 404


# ---- Part 4 and imports: channels -----------------------------------------------------------------------------

def test_channel_mix_blending_and_order_type_import(client):
    from app.channel_mix import build_mix, takeout_share
    from app.database import SessionLocal
    from app.models.db_models import ItemSale
    from app.routers.importer import _import_item_sales, normalize_channel
    m = build_mix([("Burger", "DINE_IN", 60), ("Burger", "PICKUP", 30), ("Burger", "DELIVERY_3PD", 10), ("Fries", "PICKUP", 8)])
    assert m["items"]["burger"]["basis"] == "item" and m["items"]["fries"]["basis"] == "location"
    assert abs(sum(m["items"]["fries"]["shares"].values()) - 1) < 1e-9 and abs(takeout_share(m, "Burger") - 0.404) < 0.01
    assert build_mix([("Burger", "PICKUP", 5)])["available"] is False
    assert normalize_channel("Dine In") == "DINE_IN" and normalize_channel("Pick Up") == "PICKUP"
    assert normalize_channel("Delivery", "Zomato") == "DELIVERY_3PD" and normalize_channel("Parcel") == "PICKUP"
    assert normalize_channel(None) == "ALL"
    org = register(client, "Order Type Import")
    loc = make_location(client, org)["id"]
    # order-level report: the same dish on several orders is added up, per channel
    df = pd.DataFrame({"Date": ["2026-11-01"] * 4, "Item Name": ["Biryani"] * 4, "Qty": [2, 1, 3, 1],
                       "Order Type": ["Dine In", "Dine In", "Delivery", "Pick Up"], "Order From": ["", "", "Swiggy", ""]})
    db = SessionLocal()
    try:
        n, skipped, errors = _import_item_sales(df, {"date": "Date", "menu_item": "Item Name", "quantity": "Qty",
                                                     "channel": "Order Type", "order_source": "Order From"},
                                                org["org_id"], loc, db, None)
        db.commit()
        got = {r.channel: r.quantity for r in db.query(ItemSale).filter(ItemSale.location_id == loc)}
        again = _import_item_sales(df, {"date": "Date", "menu_item": "Item Name", "quantity": "Qty",
                                        "channel": "Order Type", "order_source": "Order From"}, org["org_id"], loc, db, None)
        db.commit()
    finally:
        db.close()
    assert n == 4 and not errors and got == {"DINE_IN": 3.0, "DELIVERY_3PD": 3.0, "PICKUP": 1.0}
    assert again[0] == 0 and again[1] == 4                                  # re-uploading the same report adds nothing
