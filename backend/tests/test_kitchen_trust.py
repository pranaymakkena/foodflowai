import math
from datetime import timedelta

from tests.conftest import register
from tests.test_india import india, make_in_location


def _store_with_sales(client, name, skip_days=()):
    """60 days of a steady dish, 5 days of a new one; returns (org, loc, today)."""
    from app.us_calendar import local_today
    org = india(client, name)
    loc = make_in_location(client, org, timezone="Asia/Kolkata")
    today = local_today("Asia/Kolkata")
    rows = []
    for i in range(60, 0, -1):
        if i in skip_days:
            continue
        d = today - timedelta(days=i)
        rows.append({"sale_date": d.isoformat(), "menu_item_name": "Veg Thali", "quantity": 80 + 4 * d.weekday(),
                     "daypart": "lunch", "revenue": 8000})
        if i <= 5:
            rows.append({"sale_date": d.isoformat(), "menu_item_name": "Mango Lassi", "quantity": 20,
                         "daypart": "lunch", "revenue": 1200})
    for i in range(0, len(rows), 400):
        assert client.post("/sales/items", json={"location_id": loc["id"], "rows": rows[i:i + 400]},
                           headers=org["headers"]).status_code == 200
    r = client.post("/forecast/generate", json={"location_id": loc["id"], "horizon_days": 7}, headers=org["headers"])
    assert r.status_code == 200, r.text
    return org, loc, today


def test_low_confidence_buffer_chef_change_and_sold_out(client):
    org, loc, today = _store_with_sales(client, "Trust Canteen")
    h = org["headers"]
    assert client.post("/prep/plan/generate", json={"location_id": loc["id"]}, headers=h).status_code == 200
    tasks = {t["menu_item_name"]: t for t in client.get(f"/prep/plan?location_id={loc['id']}", headers=h).json()["tasks"]}

    thali, lassi = tasks["Veg Thali"], tasks["Mango Lassi"]
    assert thali["low_confidence"] is False and thali["buffer_pct"] == 0
    assert lassi["low_confidence"] is True and lassi["data_sufficiency"] == "insufficient"
    assert lassi["buffer_pct"] == 0.2 and lassi["planned_qty"] >= math.ceil(lassi["forecast_qty"] * 1.2 - 1e-6)

    # The chef's number survives a rebuild of the plan (e.g. after a busy-day override)
    orig = thali["planned_qty"]
    r = client.patch(f"/prep/tasks/{thali['id']}", json={"planned_qty": orig + 40, "adjust_reason": "Bulk order"}, headers=h)
    assert r.status_code == 200 and r.json()["adjusted_from_qty"] == orig and r.json()["adjust_reason"] == "Bulk order"
    assert client.post("/prep/plan/generate", json={"location_id": loc["id"]}, headers=h).status_code == 200
    kept = {t["menu_item_name"]: t for t in client.get(f"/prep/plan?location_id={loc['id']}", headers=h).json()["tasks"]}
    assert kept["Veg Thali"]["planned_qty"] == orig + 40
    back = client.patch(f"/prep/tasks/{kept['Veg Thali']['id']}", json={"planned_qty": orig}, headers=h).json()
    assert back["adjusted_from_qty"] is None and back["adjust_reason"] is None

    # Sold out: recorded, and fed to the forecast's stock-out cleaning
    lassi = kept["Mango Lassi"]                  # untouched tasks are recreated on a rebuild
    r = client.patch(f"/prep/tasks/{lassi['id']}", json={"sold_out": True}, headers=h)
    assert r.status_code == 200 and r.json()["sold_out"] is True
    from app.database import SessionLocal
    from app.forecast_context import kitchen_sold_out_days
    db = SessionLocal()
    try:
        assert today in kitchen_sold_out_days(db, org["org_id"], loc["id"])["mango lassi"]
    finally:
        db.close()

    # Another organization can't touch these tasks
    other = register(client, "Other Canteen")
    assert client.patch(f"/prep/tasks/{lassi['id']}", json={"planned_qty": 1}, headers=other["headers"]).status_code == 404


def test_missing_sales_days_are_flagged_unless_closed(client):
    org, loc, today = _store_with_sales(client, "Gap Canteen", skip_days=(2, 3))
    h = org["headers"]
    # A day where only a few plates were entered is flagged as incomplete
    d4 = (today - timedelta(days=6)).isoformat()       # a day with only the thali (no lassi sales)
    assert client.post("/sales/items", json={"location_id": loc["id"], "replace_existing": True, "rows": [
        {"sale_date": d4, "menu_item_name": "Veg Thali", "quantity": 5, "daypart": "lunch", "revenue": 500}]},
        headers=h).status_code == 200
    actions = client.get(f"/hq/store/{loc['id']}", headers=h).json()["actions"]
    gaps = [a for a in actions if a["type"] == "missing_sales" and not a.get("partial")]
    part = [a for a in actions if a["type"] == "missing_sales" and a.get("partial")]
    assert part and part[0]["count"] == 1 and "incomplete" in part[0]["message"]
    todo = {"missing_sales": gaps[0]}
    assert todo["missing_sales"]["count"] == 2 and "No sales entered for" in todo["missing_sales"]["message"]

    from app.database import SessionLocal
    from app.models.db_models import StoreClosure
    db = SessionLocal()
    try:
        d = today - timedelta(days=2)
        db.add(StoreClosure(organization_id=org["org_id"], location_id=loc["id"], start_date=d, end_date=d, reason="Power cut"))
        db.commit()
    finally:
        db.close()
    gaps = [a for a in client.get(f"/hq/store/{loc['id']}", headers=h).json()["actions"]
            if a["type"] == "missing_sales" and not a.get("partial")]
    assert gaps[0]["count"] == 1
