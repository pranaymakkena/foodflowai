"""
Register → Create organization → Add locations → Upload sales → Map data → Import →
Configure menu → Generate forecast → View prep plan → Record inventory → Record waste → View ROI,
with a second organization verifying none of it leaks.
"""
import io
from datetime import timedelta

import numpy as np

from tests.conftest import register


def test_full_customer_workflow(client):
    from app.us_calendar import local_today

    # Register (organization + trial are created automatically)
    signup = client.post("/auth/signup", json={
        "email": "owner@lonestarburgers.com", "password": "Burgers2026", "full_name": "Dana Ruiz",
        "business_name": "Lone Star Burgers", "business_type": "franchise_operator", "location_count": 2})
    assert signup.status_code == 200, signup.text
    h = {"Authorization": f"Bearer {signup.json()['access_token']}"}
    org_id = signup.json()["organization_id"]

    # Locations
    locs = []
    for name, city in (("Austin – 6th St", "Austin"), ("Dallas – Deep Ellum", "Dallas")):
        r = client.post(f"/organizations/{org_id}/locations", json={
            "name": name, "city": city, "state": "TX", "zip_code": "78701", "timezone": "America/Chicago"}, headers=h)
        assert r.status_code == 200, r.text
        locs.append(r.json()["id"])
    austin = locs[0]

    # Upload a POS export with its own column names
    today = local_today("America/Chicago")
    rng = np.random.default_rng(7)
    lines = ["Business Date,Item,Qty Sold,Day Part,Net Sales"]
    for i in range(70, 0, -1):
        d = today - timedelta(days=i)
        boost = 1.5 if d.weekday() >= 4 else 1.0
        for item, base, price in (("Classic Burger", 80, 11.0), ("Fries", 120, 4.0)):
            q = max(0, int(rng.normal(base * boost, base * 0.07)))
            lines.append(f"{d.strftime('%m/%d/%Y')},{item},{q},Lunch,{q * price:.2f}")
    lines.append(f"{today.strftime('%m/%d/%Y')},,5,Lunch,10")           # bad row: no item
    csv_bytes = ("\n".join(lines) + "\n").encode()

    prev = client.post("/importer/preview", data={"import_type": "csv_item_sales"},
                       files={"file": ("toast_product_mix.csv", io.BytesIO(csv_bytes), "text/csv")}, headers=h)
    assert prev.status_code == 200, prev.text
    p = prev.json()
    mapping = {k: v for k, v in p["suggested_mapping"].items() if v}
    # Auto-detection maps the POS's own column names
    assert mapping["date"] == "business_date" and mapping["quantity"] == "qty_sold"
    assert mapping["menu_item"] == "item" and mapping["daypart"] == "day_part" and mapping["revenue"] == "net_sales"

    conf = client.post("/importer/confirm", json={"upload_key": p["upload_key"], "import_type": "csv_item_sales",
                                                  "mapping": mapping, "location_id": austin}, headers=h)
    assert conf.status_code == 200, conf.text
    c = conf.json()
    assert c["rows_imported"] == 140 and c["rows_failed"] == 1
    assert "menu item is empty" in c["errors"][0]
    # Re-importing the same file skips every row as a duplicate
    prev2 = client.post("/importer/preview", data={"import_type": "csv_item_sales"},
                        files={"file": ("toast_product_mix.csv", io.BytesIO(csv_bytes), "text/csv")}, headers=h).json()
    again = client.post("/importer/confirm", json={"upload_key": prev2["upload_key"], "import_type": "csv_item_sales",
                                                   "mapping": mapping, "location_id": austin}, headers=h).json()
    assert again["rows_imported"] == 0 and again["rows_skipped"] == 141
    jobs = client.get("/imports/", headers=h).json()
    assert len(jobs) == 2 and jobs[0]["source"] == "csv_item_sales"

    # Configure menu & recipe
    beef = client.post("/menu/ingredients", json={"name": "Ground Beef", "unit": "lb", "unit_cost": 4.25,
                                                  "pack_size": 10, "lead_time_days": 1}, headers=h).json()
    client.post("/menu/", json={"name": "Core", "location_id": austin, "items": [
        {"dish_name": "Classic Burger", "category": "main", "serving_size": 6, "selling_price": 11, "cost_per_serving": 3},
        {"dish_name": "Fries", "category": "side", "serving_size": 4, "selling_price": 4, "cost_per_serving": 0.8}]}, headers=h)
    burger = next(i for i in client.get(f"/menu/location/{austin}/items", headers=h).json() if i["dish_name"] == "Classic Burger")
    assert client.put(f"/menu/items/{burger['id']}/recipes", json=[
        {"ingredient_name": "Ground Beef", "ingredient_id": beef["id"], "quantity": 4, "unit": "oz", "yield_pct": 80}],
        headers=h).status_code == 200

    # Forecast
    fc = client.post("/forecast/generate", json={"location_id": austin, "horizon_days": 7}, headers=h)
    assert fc.status_code == 200, fc.text
    f = fc.json()
    assert {i["menu_item_name"] for i in f["items"]} == {"Classic Burger", "Fries"}
    assert f["backtest"]["available"] is True

    # Prep plan for tomorrow
    tomorrow = (today + timedelta(days=1)).isoformat()
    assert client.post("/prep/plan/generate", json={"location_id": austin, "prep_date": tomorrow}, headers=h).status_code == 200
    plan = client.get(f"/prep/plan?location_id={austin}&prep_date={tomorrow}", headers=h).json()
    task = next(t for t in plan["tasks"] if t["menu_item_name"] == "Classic Burger")
    beef_need = next(r for r in plan["requirements"]["ingredients"] if r["ingredient_name"] == "Ground Beef")
    assert abs(beef_need["required_qty"] - task["planned_qty"] * 5 / 16) < 1e-3        # 4 oz ÷ 80% yield (3 dp)

    # Waste
    assert client.post("/waste/", json={"location_id": austin, "item_name": "Ground Beef", "waste_lbs": 3,
                                        "reason": "overproduction"}, headers=h).status_code == 200

    # ROI: uncosted waste is valued from the ingredient's price, not a generic $/lb
    roi = client.get(f"/roi/summary?location_id={austin}", headers=h).json()
    assert abs(roi["period"]["waste_cost_usd"] - 3 * 4.25) < 0.01
    assert roi["addressable_waste_usd"] > 0

    # HQ sees both stores
    hq = client.get("/hq/overview", headers=h).json()
    assert hq["totals"]["locations"] == 2 and hq["totals"]["sales_usd"] > 0

    # A second organization sees none of it
    other = register(client, "Other Diner")
    oh = other["headers"]
    assert client.get("/imports/", headers=oh).json() == []
    assert client.get(f"/forecast?location_id={austin}", headers=oh).status_code == 404
    assert client.get(f"/prep/plan?location_id={austin}", headers=oh).status_code == 404
    assert client.get(f"/menu/location/{austin}/items", headers=oh).json() == []
    assert client.get("/hq/overview", headers=oh).json()["totals"]["locations"] == 0
    assert all(i["name"] != "Ground Beef" for i in client.get("/menu/ingredients", headers=oh).json())
    assert client.post("/importer/confirm", json={"upload_key": p["upload_key"], "import_type": "csv_item_sales",
                                                  "mapping": mapping}, headers=oh).status_code == 404
