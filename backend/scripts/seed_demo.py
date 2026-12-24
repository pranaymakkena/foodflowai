"""
Seed a LOCAL demo database through the API (for screenshots / manual QA).

    python scripts/seed_demo.py http://localhost:8000

Refuses to run against anything but localhost.
"""
import sys
from datetime import date, timedelta

import httpx
import numpy as np

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
assert BASE.startswith(("http://localhost", "http://127.0.0.1")), "seed_demo only runs against a local API"
c = httpx.Client(base_url=BASE, timeout=120)

EMAIL, PW = "owner@lonestarburgers.com", "Burgers2026"
r = c.post("/auth/login", json={"email": EMAIL, "password": PW})
if r.status_code != 200:
    r = c.post("/auth/signup", json={"email": EMAIL, "password": PW, "full_name": "Dana Ruiz",
                                     "business_name": "Lone Star Burgers", "business_type": "franchise_operator",
                                     "location_count": 3})
    r.raise_for_status()
tok = r.json()
h = {"Authorization": f"Bearer {tok['access_token']}"}
org = tok["organization_id"]

locs = c.get(f"/organizations/{org}/locations", headers=h).json()
if not locs:
    region = c.post(f"/organizations/{org}/regions", json={"name": "Central Texas"}, headers=h).json()
    for name, city, zp in (("Austin – 6th Street", "Austin", "78701"), ("Dallas – Deep Ellum", "Dallas", "75226"),
                           ("Houston – Heights", "Houston", "77008")):
        c.post(f"/organizations/{org}/locations", json={"name": name, "address": "100 Main St", "city": city,
                                                        "state": "TX", "zip_code": zp, "timezone": "America/Chicago",
                                                        "region_id": region["id"]}, headers=h).raise_for_status()
    locs = c.get(f"/organizations/{org}/locations", headers=h).json()

today = date.today()
rng = np.random.default_rng(3)
items = [("Classic Burger", 85, 11.0), ("Chicken Sandwich", 60, 10.5), ("Fries", 140, 4.0), ("Veggie Burger", 25, 11.5)]
for k, loc in enumerate(locs):
    scale = [1.0, 0.8, 1.2][k % 3]
    rows = []
    for i in range(84, 0, -1):
        d = today - timedelta(days=i)
        boost = [0.9, 0.85, 0.95, 1.0, 1.3, 1.6, 1.4][d.weekday()]
        for name, base, price in items:
            q = max(0, int(rng.normal(base * boost * scale, base * 0.08)))
            rows.append({"sale_date": d.isoformat(), "menu_item_name": name, "quantity": q * 0.6,
                         "daypart": "lunch", "revenue": round(q * 0.6 * price, 2)})
            rows.append({"sale_date": d.isoformat(), "menu_item_name": name, "quantity": q * 0.4,
                         "daypart": "dinner", "revenue": round(q * 0.4 * price, 2)})
    for j in range(0, len(rows), 500):
        c.post("/sales/items", json={"location_id": loc["id"], "rows": rows[j:j + 500]}, headers=h)

ings = {i["name"]: i for i in c.get("/menu/ingredients", headers=h).json()}
for name, unit, cost, pack, lead in (("Ground Beef", "lb", 4.25, 10, 1), ("Chicken Breast", "lb", 3.6, 40, 1),
                                     ("Burger Buns", "each", 0.32, 48, 2), ("Potatoes", "lb", 0.7, 50, 2),
                                     ("Cheddar Slices", "each", 0.18, 160, 3), ("Veggie Patty", "each", 1.4, 24, 3)):
    if name not in ings:
        ings[name] = c.post("/menu/ingredients", json={"name": name, "unit": unit, "unit_cost": cost,
                                                       "pack_size": pack, "lead_time_days": lead,
                                                       "supplier": "Sysco"}, headers=h).json()
recipes = {
    "Classic Burger": [("Ground Beef", 5, "oz", 85), ("Burger Buns", 1, "each", 100), ("Cheddar Slices", 1, "each", 100)],
    "Chicken Sandwich": [("Chicken Breast", 6, "oz", 80), ("Burger Buns", 1, "each", 100)],
    "Fries": [("Potatoes", 6, "oz", 75)],
    "Veggie Burger": [("Veggie Patty", 1, "each", 100), ("Burger Buns", 1, "each", 100)],
}
for loc in locs:
    menu_items = c.get(f"/menu/location/{loc['id']}/items", headers=h).json()
    if not menu_items:
        c.post("/menu/", json={"name": "Core Menu", "location_id": loc["id"], "items": [
            {"dish_name": n, "category": "side" if n == "Fries" else "main", "serving_size": 6,
             "selling_price": p, "cost_per_serving": round(p * 0.3, 2)} for n, _, p in items]}, headers=h)
        menu_items = c.get(f"/menu/location/{loc['id']}/items", headers=h).json()
    for mi in menu_items:
        lines = [{"ingredient_name": n, "ingredient_id": ings[n]["id"], "quantity": q, "unit": u, "yield_pct": y}
                 for n, q, u, y in recipes.get(mi["dish_name"], [])]
        c.put(f"/menu/items/{mi['id']}/recipes", json=lines, headers=h)
    for name, stock in (("Ground Beef", 18), ("Chicken Breast", 30), ("Burger Buns", 120), ("Potatoes", 60),
                        ("Cheddar Slices", 200), ("Veggie Patty", 12)):
        c.post(f"/inventory/?location_id={loc['id']}&ingredient_id={ings[name]['id']}",
               json={"current_stock": 0, "reorder_level": stock * 0.8, "avg_daily_usage": 0}, headers=h)
        c.post("/stock/movements", json={"location_id": loc["id"], "ingredient_id": ings[name]["id"],
                                         "movement_type": "purchase", "quantity": stock, "unit_cost": ings[name]["unit_cost"],
                                         "supplier": "Sysco", "expires_on": (today + timedelta(days=2 if name == "Ground Beef" else 9)).isoformat()},
               headers=h)
    for i in range(1, 45):
        d = today - timedelta(days=i)
        lbs = float(round(rng.uniform(2, 9) * (1.2 if i > 30 else 0.9), 1))
        c.post("/waste/", json={"location_id": loc["id"], "item_name": "Ground Beef", "waste_lbs": lbs,
                                "waste_cost": round(lbs * 4.25, 2), "reason": ["overproduction", "spoilage", "prep_error"][i % 3],
                                "waste_date": d.isoformat()}, headers=h)
    c.post("/forecast/generate", json={"location_id": loc["id"], "horizon_days": 7}, headers=h).raise_for_status()
    c.post("/prep/plan/generate", json={"location_id": loc["id"], "prep_date": (today + timedelta(days=1)).isoformat()}, headers=h)
    c.post("/prep/plan/generate", json={"location_id": loc["id"]}, headers=h)

c.post("/roi/baseline", json={"start_date": (today - timedelta(days=44)).isoformat(),
                              "end_date": (today - timedelta(days=31)).isoformat()}, headers=h)
c.post("/billing/payment-requests", json={"plan_code": "growth", "interval": "month"}, headers=h)
print(f"seeded {len(locs)} locations for {EMAIL} / {PW}")
