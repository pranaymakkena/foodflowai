"""
Seed a LOCAL demo account for Kammani, a Telangana snack counter in Hyderabad (simulated data, about 45 items a day),
through the app's own API, as the owner would set it up:
    python sample_data/make_kammani_data.py                      # (re)generate the files first
    python backend/scripts/seed_demo_kammani.py http://localhost:8000
Login: kammani.demo@example.com / Kammani2026 (local demo only; the script refuses non-localhost URLs).
Creates the menu exactly as on the shop's board (prices, recipes), imports a year of sales by order type and the meal
logs, records closures, local events and waste, sets the "before FoodFlow AI" baseline, then builds the forecast and
today's prep list. Running it again only adds what is missing.
"""
import csv
import json
import os
import sys
import time
from datetime import date, timedelta

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
assert BASE.startswith(("http://localhost", "http://127.0.0.1")), "seed_demo_kammani only runs against a local API"
DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "sample_data", "kammani")
EMAIL, PW = "kammani.demo@example.com", "Kammani2026"
KG_PER_LB = 0.45359237
STORE = {"name": "Kammani - Hyderabad", "city": "Hyderabad", "state": "Telangana", "zip_code": "500032",
         "address": "Gachibowli, Hyderabad", "timezone": "Asia/Kolkata", "latitude": 17.4401, "longitude": 78.3489}
GO_LIVE = date(2026, 11, 10)

c = httpx.Client(base_url=BASE, timeout=300)
_send = c.send


def _send_with_retry(request, **kw):
    for _ in range(10):                      # the API allows 200 requests a minute
        r = _send(request, **kw)
        if r.status_code != 429:
            return r
        time.sleep(15)
    return r


c.send = _send_with_retry


def ok(r):
    if r.status_code >= 400:
        sys.exit(f"{r.request.method} {r.request.url} -> {r.status_code} {r.text[:400]}")
    return r.json()


def iso(day: str) -> str:
    day = day.strip()
    return day if day[4:5] == "-" else f"{day[6:10]}-{day[3:5]}-{day[:2]}"


r = c.post("/auth/login", json={"email": EMAIL, "password": PW})
if r.status_code != 200:
    r = c.post("/auth/signup", json={"email": EMAIL, "password": PW, "full_name": "Kammani Owner",
                                     "business_name": "Kammani", "business_type": "independent_restaurant",
                                     "location_count": 1, "country": "IN"})
tok = ok(r)
assert tok["market"] == "IN", tok
h = {"Authorization": f"Bearer {tok['access_token']}"}
org = tok["organization_id"]

locs = {l["name"]: l for l in ok(c.get(f"/organizations/{org}/locations", headers=h))}
if STORE["name"] not in locs:
    ok(c.post(f"/organizations/{org}/locations", json=STORE, headers=h))
    locs = {l["name"]: l for l in ok(c.get(f"/organizations/{org}/locations", headers=h))}
loc = locs[STORE["name"]]
lid = loc["id"]
ok(c.put(f"/organizations/{org}/locations/{lid}", json={"name": STORE["name"], "latitude": STORE["latitude"],
                                                       "longitude": STORE["longitude"]}, headers=h))
print(f"store: {STORE['name']} (id {lid})")

# Ingredients and the menu with recipes
spec = json.load(open(os.path.join(DATA, "menu.json"), encoding="utf-8"))
have = {i["name"]: i for i in ok(c.get("/menu/ingredients", headers=h))}
for name, ing in spec["ingredients"].items():
    if name not in have:
        have[name] = ok(c.post("/menu/ingredients", json={"name": name, "unit": ing["unit"], "unit_cost": ing["unit_cost"],
                                                          "supplier": ing["supplier"], "lead_time_days": 1}, headers=h))
items = {i["dish_name"]: i for i in ok(c.get(f"/menu/location/{lid}/items", headers=h))}
if not items:
    ok(c.post("/menu/", json={"name": "Kammani Menu", "location_id": lid, "items": [
        {"dish_name": m["dish_name"], "category": m["category"], "selling_price": m["selling_price"],
         "serving_size": m["serving_size"], "cost_per_serving": m["cost_per_serving"],
         "shelf_life_hours": m["shelf_life_hours"], "batch_size": 1, "min_batch": 1,
         "recipes": [{"ingredient_name": x["ingredient"], "ingredient_id": have[x["ingredient"]]["id"],
                      "quantity": x["quantity"], "unit": x["unit"]} for x in m["recipe"]]}
        for m in spec["menu"]]}, headers=h))
    items = {i["dish_name"]: i for i in ok(c.get(f"/menu/location/{lid}/items", headers=h))}
print(f"menu: {len(items)} dishes, {len(spec['ingredients'])} ingredients")


def imp(kind, fname):
    with open(os.path.join(DATA, fname), "rb") as fh:
        p = ok(c.post("/importer/preview", data={"import_type": kind}, files={"file": (fname, fh, "text/csv")}, headers=h))
    mapping = {k: v for k, v in p["suggested_mapping"].items() if v}
    res = ok(c.post("/importer/confirm", json={"upload_key": p["upload_key"], "import_type": kind, "mapping": mapping,
                                               "location_id": lid}, headers=h))
    print(f"  {fname:18} {res['message']}")


already = ok(c.get("/sales/items", params={"location_id": lid, "days": 400}, headers=h))
if not already:
    imp("csv_item_sales", "item_sales.csv")
    imp("csv_sales", "meal_logs.csv")

ev = json.load(open(os.path.join(DATA, "events.json"), encoding="utf-8"))
# Closed days: left out of training, so they aren't read as days nobody came
closed = {(x["start_date"], x.get("reason")) for x in ok(c.get("/forecast/closures", params={"location_id": lid}, headers=h))} \
    if isinstance(ok(c.get("/forecast/closures", params={"location_id": lid}, headers=h)), list) else set()
if not closed:
    for x in ev["closures"]:
        ok(c.post("/forecast/closures", json={"location_id": lid, "start_date": x["date"], "end_date": x["date"],
                                             "reason": x["reason"]}, headers=h))
# Local events, past and upcoming (past ones teach the store how much an event lifts its sales)
existing = ok(c.get("/events", params={"location_id": lid, "days": 120, "past_days": 400}, headers=h))
names = {e["name"] for e in existing.get("upcoming", []) + existing.get("past", [])}
for e in ev["events"]:
    if e["name"] not in names:
        ok(c.post("/events", json={"location_id": lid, **e}, headers=h))
print(f"closures: {len(ev['closures'])} | local events: {len(ev['events'])}")

# Waste logged on the Waste page in the last four months
if not ok(c.get("/waste/", params={"location_id": lid}, headers=h)):
    rows = list(csv.DictReader(open(os.path.join(DATA, "waste_log.csv"), encoding="utf-8")))
    for w in rows:
        ok(c.post("/waste/", json={"location_id": lid, "item_name": w["item_name"], "item_type": "menu_item",
                                   "waste_lbs": round(float(w["waste_kg"]) / KG_PER_LB, 3),
                                   "waste_cost": float(w["waste_cost_inr"]), "reason": w["reason"],
                                   "waste_date": iso(w["waste_date"])}, headers=h))
    print(f"waste records: {len(rows)}")

# Money saved: before FoodFlow AI = the ten weeks before it was switched on
ok(c.post("/roi/baseline", json={"start_date": (GO_LIVE - timedelta(days=75)).isoformat(),
                                 "end_date": (GO_LIVE - timedelta(days=1)).isoformat(), "location_id": lid,
                                 "notes": "Before FoodFlow AI"}, headers=h))

# A known bulk order for the Sankranti eve: 30 Jonna Rotte for an office lunch
overrides = ok(c.get("/forecast/overrides", params={"location_id": lid}, headers=h))
if not any(o.get("label") == "Bulk order" for o in overrides):
    jonna = items.get("Jonna Rotte (1 pc)")
    ok(c.post("/forecast/overrides", json={"location_id": lid, "menu_item_id": jonna["id"] if jonna else None,
                                           "menu_item_name": "Jonna Rotte (1 pc)", "daypart": "lunch",
                                           "start_date": "2027-01-13", "end_date": "2027-01-13",
                                           "override_type": "LOCAL_EVENT", "multiplier": 1, "additive_units": 30,
                                           "label": "Bulk order", "notes": "Office Sankranti lunch"}, headers=h))

t0 = time.time()
f = ok(c.post("/forecast/generate", json={"location_id": lid, "horizon_days": 30}, headers=h))
bt = f.get("backtest") or {}
print(f"forecast ({time.time() - t0:.1f}s): {f['method']} - {f['reason']}")
for m in ("seasonal_naive", "weekday_average", "xgboost"):
    if bt.get(m):
        print(f"  backtest {m:16s} WAPE {bt[m]['wape']:.1%}  bias {bt[m]['bias_pct']:+.1%}  MAE {bt[m]['mae']:.2f} plates")
plan = c.post("/prep/plan/generate", json={"location_id": lid}, headers=h)
if plan.status_code == 200:
    p = ok(c.get("/prep/plan", params={"location_id": lid}, headers=h))
    print(f"prep list {p['prep_date']}: {len(p['tasks'])} dishes, {sum(t['planned_qty'] for t in p['tasks']):.0f} plates")
print(f"seeded Kammani demo: {EMAIL} / {PW}")
