"""Local events: impact rules, effect on the forecast, learned calibration, and imports."""
import json
from datetime import date, timedelta

import httpx
import pytest

from app import local_events as le
from tests.conftest import register
from tests.test_core import make_location


def test_impact_rules():
    assert le.auto_impact(10000, 0.5) == 0.10                 # 5k-20k next door
    assert le.auto_impact(30000, 2) == pytest.approx(0.09)    # 15% x 0.6
    assert le.auto_impact(500, 4) == pytest.approx(0.009)     # 3% x 0.3
    assert le.auto_impact(50000, 8) == 0                      # too far
    assert le.auto_impact(None, None) == 0.05                 # nothing known
    assert le.auto_impact(50000, 0.2, calibration=5) == le.MAX_AUTO_IMPACT
    # 10% on dinner, half the dish's sales are at dinner -> +5% for the day
    assert le.apply_events(100, {"lunch": 0.5, "dinner": 0.5}, [(0.10, "dinner")]) == pytest.approx(105)
    assert le.apply_events(100, {"lunch": 0.5, "dinner": 0.5}, [(0.10, "all_day")]) == pytest.approx(110)
    assert le.apply_events(100, {}, [(0.10, "dinner")]) == pytest.approx(110)       # no mix: whole day
    assert le.apply_events(100, {"breakfast": 1.0}, [(0.10, "dinner")]) == pytest.approx(100)   # breakfast-only dish
    assert le.apply_events(100, None, [(0.1, "all_day"), (0.2, "all_day")]) == pytest.approx(132)
    assert le.apply_events(100, None, [(-0.3, "all_day")]) == pytest.approx(70)


def test_measured_lift_and_calibration():
    d = date(2026, 3, 14)                                       # a Saturday
    totals = {d - timedelta(days=7 * k): 100.0 for k in range(1, 5)}
    totals[d] = 130.0
    totals[d - timedelta(days=14)] = 300.0                     # an earlier event day: left out of "usual"
    assert le.measured_lift(totals, d, {d, d - timedelta(days=14)}) == pytest.approx(0.30)
    assert le.measured_lift({d: 50.0}, d, {d}) is None          # no history
    assert le.calibration_from([(0.2, 0.1), (0.3, 0.1)]) == (1.0, 2)          # too few
    assert le.calibration_from([(0.2, 0.1), (0.3, 0.1), (0.1, 0.1)]) == (2.0, 3)
    assert le.calibration_from([(1.0, 0.05)] * 3)[0] == 3.0                  # capped
    assert le.haversine_km(12.97, 77.59, 12.98, 77.59) == pytest.approx(1.11, abs=0.01)


def _seed(org, loc, d, qty=100.0, share=None):
    from app.database import SessionLocal
    from app.models.db_models import ForecastRun, ItemForecast
    db = SessionLocal()
    run = ForecastRun(organization_id=org["org_id"], location_id=loc["id"], version=1, method_selected="xgboost")
    db.add(run)
    db.flush()
    for name in ("Burger", "Salad"):
        db.add(ItemForecast(organization_id=org["org_id"], location_id=loc["id"], forecast_run_id=run.id,
                            forecast_date=d, menu_item_name=name, predicted_qty=qty,
                            explanation=json.dumps({"daypart_share": share or {"lunch": 0.5, "dinner": 0.5}})))
    db.commit()
    db.close()


def _effective(org, loc, d):
    from app.database import SessionLocal
    from app.demand_adjust import effective_forecasts
    db = SessionLocal()
    try:
        return {e["menu_item_name"]: e for e in effective_forecasts(db, org["org_id"], loc["id"], d, d)}
    finally:
        db.close()


def test_event_changes_forecast(client, org_b):
    org = register(client, "Event Co")
    loc = make_location(client, org)
    h = org["headers"]
    d = date.today() + timedelta(days=4)
    _seed(org, loc, d)
    ev = client.post("/events", json={"location_id": loc["id"], "name": "Stadium concert", "category": "concert",
                                      "start_date": d.isoformat(), "daypart": "dinner",
                                      "expected_attendance": 12000, "distance_km": 0.6}, headers=h)
    assert ev.status_code == 200, ev.text
    assert ev.json()["effect_pct"] == 10.0 and ev.json()["effect_source"] == "estimate"
    eff = _effective(org, loc, d)
    assert eff["Burger"]["predicted_qty"] == pytest.approx(105) and eff["Burger"]["baseline_qty"] == 100
    assert "Event: Stadium concert +10% (dinner)" in eff["Burger"]["explanation_tags"]
    # The extra demand is at dinner, so the daypart mix moves with it (staffing reads this)
    assert eff["Burger"]["daypart_share"]["dinner"] == pytest.approx(55 / 105, abs=1e-3)
    assert eff["Burger"]["daypart_share"]["lunch"] == pytest.approx(50 / 105, abs=1e-3)

    # The manager's own estimate wins; a dish with its own local-event override is left alone
    client.put(f"/events/{ev.json()['id']}", json={"location_id": loc["id"], "name": "Stadium concert",
                                                   "start_date": d.isoformat(), "impact_pct": 20}, headers=h)
    from app.database import SessionLocal
    from app.models.db_models import DemandOverride, OverrideType
    db = SessionLocal()
    db.add(DemandOverride(organization_id=org["org_id"], location_id=loc["id"], menu_item_name="Salad", start_date=d,
                          end_date=d, override_type=OverrideType.LOCAL_EVENT, multiplier=1.5, label="Fair"))
    db.commit()
    db.close()
    eff = _effective(org, loc, d)
    assert eff["Burger"]["predicted_qty"] == pytest.approx(120)
    assert eff["Salad"]["predicted_qty"] == pytest.approx(150)                 # override only, no double count

    lst = client.get(f"/events?location_id={loc['id']}", headers=h).json()
    assert [e["name"] for e in lst["upcoming"]] == ["Stadium concert"] and lst["upcoming"][0]["effect_source"] == "manager"
    # Validation and other organizations
    bad = {"location_id": loc["id"], "name": "x", "start_date": d.isoformat()}
    assert client.post("/events", json={**bad, "end_date": (d - timedelta(days=1)).isoformat()}, headers=h).status_code == 422
    assert client.post("/events", json={**bad, "category": "rave"}, headers=h).status_code == 422
    assert client.post("/events", json={**bad, "end_date": (d + timedelta(days=30)).isoformat()}, headers=h).status_code == 422
    assert client.get(f"/events?location_id={loc['id']}", headers=org_b["headers"]).status_code in (403, 404)
    assert client.delete(f"/events/{ev.json()['id']}", headers=org_b["headers"]).status_code == 404
    assert client.delete(f"/events/{ev.json()['id']}", headers=h).status_code == 200
    assert _effective(org, loc, d)["Burger"]["predicted_qty"] == pytest.approx(100)


def test_calibration_learns_from_past_events(client):
    org = register(client, "Learn Co")
    loc = make_location(client, org)
    h = org["headers"]
    today = date.today()
    # 10 weeks of 100 units a day; three past Saturdays-ish event days sold 120 (+20%)
    event_days = [today - timedelta(days=n) for n in (7, 21, 35)]
    rows = []
    for i in range(1, 71):
        d = today - timedelta(days=i)
        rows.append({"sale_date": d.isoformat(), "menu_item_name": "Burger", "quantity": 120 if d in event_days else 100})
    assert client.post("/sales/items", json={"location_id": loc["id"], "rows": rows}, headers=h).status_code == 200
    for d in event_days:     # 10k people next door: estimate 10%, actual 20% -> calibration 2
        client.post("/events", json={"location_id": loc["id"], "name": f"Match {d}", "category": "sports",
                                     "start_date": d.isoformat(), "expected_attendance": 10000, "distance_km": 0.5},
                    headers=h)
    lst = client.get(f"/events?location_id={loc['id']}", headers=h).json()
    assert [p["measured_lift_pct"] for p in lst["past"]] == [20.0, 20.0, 20.0]
    assert lst["calibration"]["factor"] == 2.0 and lst["calibration"]["events_used"] == 3
    nxt = client.post("/events", json={"location_id": loc["id"], "name": "Next match", "start_date": (today + timedelta(days=3)).isoformat(),
                                       "expected_attendance": 10000, "distance_km": 0.5}, headers=h).json()
    assert nxt["effect_pct"] == 20.0                                           # 10% x 2


def _set_position(loc, lat=12.97, lon=77.64):
    from app.database import SessionLocal
    from app.models.db_models import Location
    db = SessionLocal()
    l = db.query(Location).get(loc["id"])
    l.latitude, l.longitude = lat, lon
    db.commit()
    db.close()


def test_import_ticketmaster_and_predicthq(client, monkeypatch):
    from app.config import settings
    from app.routers import events as ev_router
    org = register(client, "Import Co")
    loc = make_location(client, org)
    h = org["headers"]
    d = (date.today() + timedelta(days=5)).isoformat()
    tm_body = {"_embedded": {"events": [
        {"id": "G5v", "name": "Rock Night", "url": "https://tm.example/rock", "dates": {"start": {"localDate": d}},
         "classifications": [{"segment": {"name": "Music"}}],
         "_embedded": {"venues": [{"name": "Arena", "location": {"latitude": "12.975", "longitude": "77.64"}}]}}]}}
    phq_body = {"results": [{"id": "phq1", "title": "Food Fest", "category": "festivals", "start_local": f"{d}T10:00:00",
                             "end_local": f"{d}T22:00:00", "phq_attendance": 25000, "location": [77.641, 12.971]}]}
    seen = {}

    def handler(request: httpx.Request):
        seen[request.url.host] = request
        return httpx.Response(200, json=tm_body if "ticketmaster" in request.url.host else phq_body)

    monkeypatch.setattr(ev_router, "TRANSPORT", httpx.MockTransport(handler))
    assert client.post(f"/events/import?location_id={loc['id']}&provider=ticketmaster", headers=h).status_code == 503
    monkeypatch.setattr(settings, "TICKETMASTER_API_KEY", "tm-test")
    monkeypatch.setattr(settings, "PREDICTHQ_API_TOKEN", "phq-test")
    assert client.post(f"/events/import?location_id={loc['id']}&provider=ticketmaster", headers=h).status_code == 409  # no map position
    _set_position(loc)
    r = client.post(f"/events/import?location_id={loc['id']}&provider=ticketmaster", headers=h)
    assert r.status_code == 200 and r.json()["added"] == 1, r.text
    assert seen["app.ticketmaster.com"].url.params["latlong"] == "12.97,77.64"
    r = client.post(f"/events/import?location_id={loc['id']}&provider=predicthq", headers=h)
    assert r.json()["added"] == 1
    assert seen["api.predicthq.com"].headers["authorization"] == "Bearer phq-test"
    up = {e["name"]: e for e in client.get(f"/events?location_id={loc['id']}", headers=h).json()["upcoming"]}
    assert up["Rock Night"]["category"] == "concert" and up["Rock Night"]["distance_km"] == pytest.approx(0.56, abs=0.01)
    assert up["Food Fest"]["expected_attendance"] == 25000 and up["Food Fest"]["effect_pct"] == 15.0
    # The manager's choice survives a re-import, and nothing is added twice
    client.put(f"/events/{up['Rock Night']['id']}", json={"location_id": loc["id"], "name": "Rock Night",
                                                           "start_date": d, "is_active": False}, headers=h)
    r = client.post(f"/events/import?location_id={loc['id']}&provider=ticketmaster", headers=h)
    assert r.json()["added"] == 0 and r.json()["updated"] == 1
    up = {e["name"]: e for e in client.get(f"/events?location_id={loc['id']}", headers=h).json()["upcoming"]}
    assert up["Rock Night"]["is_active"] is False and len(up) == 2
    srcs = {s["provider"]: s["configured"] for s in client.get("/events/sources", headers=h).json()}
    assert srcs == {"ticketmaster": True, "predicthq": True}
