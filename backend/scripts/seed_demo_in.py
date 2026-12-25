"""
Seed a LOCAL demo database with the Indian sample data (for screenshots / manual QA), using the app's own API,
exactly as a customer would: sign up in India, add 3 locations, pick the dishes from the Indian starter menu,
import item sales and meal logs, run forecasts, build a prep list and log waste.

    python sample_data/make_indian_data.py          # (re)generate the CSVs first
    python scripts/seed_demo_in.py http://localhost:8000

Refuses to run against anything but localhost.
"""
import csv
import os
import sys
from datetime import date, timedelta

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
assert BASE.startswith(("http://localhost", "http://127.0.0.1")), "seed_demo_in only runs against a local API"
DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                    "sample_data", "indian_restaurant")
EMAIL, PW = "demo.owner@example.com", "Spice2026x"
KG_PER_LB = 0.45359237
c = httpx.Client(base_url=BASE, timeout=300)


_send = c.send


def _send_with_retry(request, **kw):
    """The API allows 200 requests a minute; wait and retry instead of failing on 429."""
    import time
    for _ in range(10):
        r = _send(request, **kw)
        if r.status_code != 429:
            return r
        time.sleep(15)
    return r


c.send = _send_with_retry


def ok(r):
    if r.status_code >= 400:
        sys.exit(f"{r.request.method} {r.request.url} -> {r.status_code} {r.text[:300]}")
    return r.json()


r = c.post("/auth/login", json={"email": EMAIL, "password": PW})
if r.status_code != 200:
    r = c.post("/auth/signup", json={"email": EMAIL, "password": PW, "full_name": "Ananya Rao",
                                     "business_name": "Spice Route Kitchens", "business_type": "franchise_operator",
                                     "location_count": 3, "country": "IN"})
tok = ok(r)
assert tok["market"] == "IN", tok
h = {"Authorization": f"Bearer {tok['access_token']}"}
org = tok["organization_id"]

LOCS = [("bengaluru", "Bengaluru - Indiranagar", "Bengaluru", "Karnataka", "560038"),
        ("hyderabad", "Hyderabad - Gachibowli", "Hyderabad", "Telangana", "500032"),
        ("chennai", "Chennai - T. Nagar", "Chennai", "Tamil Nadu", "600017")]
locs = {l["name"]: l for l in ok(c.get(f"/organizations/{org}/locations", headers=h))}
if not locs:
    region = ok(c.post(f"/organizations/{org}/regions", json={"name": "South India"}, headers=h))
    for _, name, city, state, pin in LOCS:
        ok(c.post(f"/organizations/{org}/locations", json={"name": name, "city": city, "state": state, "zip_code": pin,
                                                          "address": "12, Main Road", "region_id": region["id"]}, headers=h))
    locs = {l["name"]: l for l in ok(c.get(f"/organizations/{org}/locations", headers=h))}

dish_names = [row["dish_name"] for row in csv.DictReader(open(os.path.join(DATA, "menu.csv"), encoding="utf-8"))]
pack = ok(c.get("/starter-packs", headers=h))
key_by_name = {d["name"]: d["key"] for cat in pack["categories"] for d in cat["dishes"]}
keys = [key_by_name[n] for n in dish_names]


def imp(kind, fname, loc_id):
    with open(os.path.join(DATA, fname), "rb") as fh:
        p = ok(c.post("/importer/preview", data={"import_type": kind}, files={"file": (fname, fh, "text/csv")}, headers=h))
    mapping = {k: v for k, v in p["suggested_mapping"].items() if v}
    res = ok(c.post("/importer/confirm", json={"upload_key": p["upload_key"], "import_type": kind, "mapping": mapping,
                                               "location_id": loc_id}, headers=h))
    print(f"  {fname:32} {res['message']}")


# Dishes that compete for the same guests: a promo on one lowers the forecast for the others
GROUPS = {"Chicken Biryani": "biryani", "Veg Biryani": "biryani",
          "Butter Chicken": "curries", "Paneer Butter Masala": "curries", "Dal Makhani": "curries",
          "Butter Naan": "breads", "Tandoori Roti": "breads",
          "Masala Dosa": "tiffin", "Idli (2 pcs)": "tiffin", "Medu Vada (2 pcs)": "tiffin"}
# Bengaluru ran out of paneer on these days: dinner sales of Paneer Butter Masala were cut short and the
# stock count was 0, so the forecast fills them with estimated demand (was_imputed) before training
STOCKOUT_DAYS = ["2026-10-09", "2026-10-23", "2026-11-06"]
# Store coordinates switch on weather: NASA POWER history for training, seasonal norms for the forecast days
# (plus a live 5-day forecast when the server has OPENWEATHER_API_KEY)
COORDS = {"Bengaluru - Indiranagar": (12.9784, 77.6408), "Hyderabad - Gachibowli": (17.4401, 78.3489),
          "Chennai - T. Nagar": (13.0418, 80.2341)}


CHANNEL_OF = {"dine in": "DINE_IN", "pick up": "PICKUP", "delivery": "DELIVERY_3PD"}


def iso(day: str) -> str:
    """CSV date (DD-MM-YYYY, or already YYYY-MM-DD) -> YYYY-MM-DD for the API."""
    day = day.strip()
    return day if day[4:5] == "-" else f"{day[6:10]}-{day[3:5]}-{day[:2]}"


def sales_rows(rows, factor):
    """CSV rows -> /sales/items rows x factor, one per date, dish, meal period and order type (Zomato and Swiggy
    rows are both delivery, so they are added together first)."""
    agg = {}
    for r in rows:
        key = (iso(r["date"]), r["menu_item"], r["daypart"], CHANNEL_OF.get((r.get("order_type") or "").lower(), "ALL"))
        q, rev = agg.get(key, (0.0, 0.0))
        agg[key] = (q + float(r["quantity"]), rev + float(r["revenue"]))
    return [{"sale_date": d, "menu_item_name": n, "daypart": p, "channel": ch,
             "quantity": round(q * factor), "revenue": round(rev * factor, 2)} for (d, n, p, ch), (q, rev) in agg.items()]


def bengaluru_stockouts(loc_id):
    rows = [r for r in csv.DictReader(open(os.path.join(DATA, "item_sales_bengaluru.csv"), encoding="utf-8"))
            if r["menu_item"] == "Paneer Butter Masala" and iso(r["date"]) in STOCKOUT_DAYS and r["daypart"] == "dinner"]
    cut = sales_rows(rows, 0.25)
    if cut:
        ok(c.post("/sales/items", json={"location_id": loc_id, "rows": cut, "replace_existing": True}, headers=h))
    print(f"  paneer stockouts: {len({r['sale_date'] for r in cut})} dinner services cut short")


for tag, name, *_ in LOCS:
    loc = locs[name]
    print(name)
    r = ok(c.post("/starter-packs/import", json={"location_id": loc["id"], "dish_keys": keys}, headers=h))
    print(f"  starter dishes: {len(r['added'])} added, {len(r['skipped_existing'])} already there")
    imp("csv_item_sales", f"item_sales_{tag}.csv", loc["id"])
    imp("csv_sales", f"meal_logs_{tag}.csv", loc["id"])
    la, lo = COORDS[name]
    ok(c.put(f"/organizations/{org}/locations/{loc['id']}", json={"name": name, "latitude": la, "longitude": lo}, headers=h))
    for it in ok(c.get(f"/menu/location/{loc['id']}/items", headers=h)):
        if it["dish_name"] in GROUPS and it.get("substitution_group") != GROUPS[it["dish_name"]]:
            ok(c.put(f"/menu/items/{it['id']}", json={"substitution_group": GROUPS[it["dish_name"]]}, headers=h))
    if tag == "bengaluru":
        bengaluru_stockouts(loc["id"])
        # A new dish with no sales yet: forecast as half of Masala Dosa until it has 28 days of its own sales
        its = {i["dish_name"]: i for i in ok(c.get(f"/menu/location/{loc['id']}/items", headers=h))}
        if "Mysore Masala Dosa" not in its:
            ok(c.post(f"/menu/items/{its['Masala Dosa']['menu_id']}", json={
                "dish_name": "Mysore Masala Dosa", "category": "main", "serving_size": 1, "selling_price": 140,
                "cost_per_serving": 45, "analog_menu_item_id": its["Masala Dosa"]["id"], "analog_item_scale_factor": 0.5}, headers=h))
            print("  new dish: Mysore Masala Dosa (analog: Masala Dosa x0.5)")
        # Discount-only promo: the model lowers the other biryani's forecast that day
        promo_day = (date.today() + timedelta(days=3)).isoformat()
        existing = ok(c.get("/forecast/overrides", params={"location_id": loc["id"]}, headers=h))
        if not any(o["menu_item_name"] == "Chicken Biryani" for o in existing):
            ok(c.post("/forecast/overrides", json={"location_id": loc["id"], "menu_item_name": "Chicken Biryani",
                                                   "start_date": promo_day, "end_date": promo_day, "override_type": "PROMO",
                                                   "discount_pct": 0.2, "label": "Biryani Day"}, headers=h))
    f = ok(c.post("/forecast/generate", json={"location_id": loc["id"], "horizon_days": 30}, headers=h))
    print(f"  forecast: {f['method']} - {f['reason']} | tiers {f.get('tier_counts')} | stockouts filled {f.get('imputed_cells')}")

# Pack sizes and lead times on a few ingredients, so purchasing rounds to real pack sizes
PACKS = {"Basmati Rice": (25, 3), "Cooking Oil": (15, 3), "Atta (Wheat Flour)": (10, 3), "Maida (Refined Flour)": (10, 3),
         "Paneer": (1, 1), "Milk": (1, 1), "Butter": (0.5, 1), "Curd (Yogurt)": (5, 1), "Toor Dal": (5, 3),
         "Chicken (bone-in)": (5, 1), "Dosa Batter": (5, 1), "Idli Batter": (5, 1)}
for ing in ok(c.get("/menu/ingredients", headers=h)):
    if ing["name"] in PACKS:
        size, lead = PACKS[ing["name"]]
        ok(c.put(f"/menu/ingredients/{ing['id']}", json={
            "name": ing["name"], "unit": ing["unit"], "unit_cost": ing["unit_cost"] or 0, "supplier": ing.get("supplier"),
            "pack_size": size, "lead_time_days": lead}, headers=h))

# Waste records from the manual waste logs (kg → lb, the stored unit); skip if already logged
blr = locs["Bengaluru - Indiranagar"]
if not ok(c.get("/waste/", params={"location_id": blr["id"]}, headers=h)):
    for tag, name, *_ in LOCS:
        loc = locs[name]
        rows = list(csv.DictReader(open(os.path.join(DATA, "manual_entry", f"waste_log_{tag}.csv"), encoding="utf-8")))
        for w in rows:
            ok(c.post("/waste/", json={"location_id": loc["id"], "item_name": w["item_name"], "item_type": w["item_type"],
                                       "waste_lbs": round(float(w["waste_kg"]) / KG_PER_LB, 3),
                                       "waste_cost": float(w["waste_cost_inr"]), "reason": w["reason"],
                                       "waste_date": iso(w["waste_date"])}, headers=h))
        print(f"{name}: {len(rows)} waste records")

# ROI baseline: the 45 days before the last 30
today = date.today()
ok(c.post("/roi/baseline", json={"start_date": (today - timedelta(days=74)).isoformat(),
                                 "end_date": (today - timedelta(days=31)).isoformat(),
                                 "notes": "Before FoodFlow AI"}, headers=h))

# Tomorrow's prep list for Bengaluru, with a few tasks already done
tomorrow = (today + timedelta(days=1)).isoformat()
plan = c.post("/prep/plan/generate", json={"location_id": blr["id"], "prep_date": tomorrow}, headers=h)
if plan.status_code == 200:
    tasks = ok(c.get("/prep/plan", params={"location_id": blr["id"], "prep_date": tomorrow}, headers=h))
    tasks = tasks.get("tasks", tasks) if isinstance(tasks, dict) else tasks
    for t in tasks[:3]:
        c.patch(f"/prep/tasks/{t['id']}", json={"status": "done", "actual_prepared_qty": t.get("planned_qty") or t.get("quantity")},
                headers=h)
    print(f"prep plan for {tomorrow}: {len(tasks)} tasks")
else:
    print("prep plan:", plan.status_code, plan.text[:200])

# A brand-new outlet with 10 days of sales: forecast from Bengaluru x 0.6 until it has 28 days
PUNE = "Pune - Koregaon Park"
if PUNE not in {l["name"]: 1 for l in ok(c.get(f"/organizations/{org}/locations", headers=h))}:
    region_id = next((l.get("region_id") for l in locs.values() if l.get("region_id")), None)
    pune = ok(c.post(f"/organizations/{org}/locations", json={
        "name": PUNE, "city": "Pune", "state": "Maharashtra", "zip_code": "411001", "address": "7, North Main Road",
        "latitude": 18.5362, "longitude": 73.8940, "region_id": region_id,
        "analog_location_id": blr["id"], "analog_scale_factor": 0.6}, headers=h))
    ok(c.post("/starter-packs/import", json={"location_id": pune["id"], "dish_keys": keys}, headers=h))
    rows = list(csv.DictReader(open(os.path.join(DATA, "item_sales_bengaluru.csv"), encoding="utf-8")))
    last10 = sorted({iso(r["date"]) for r in rows})[-10:]
    mini = sales_rows([r for r in rows if iso(r["date"]) in last10], 0.6)
    for i in range(0, len(mini), 400):
        ok(c.post("/sales/items", json={"location_id": pune["id"], "rows": mini[i:i + 400]}, headers=h))
    f = ok(c.post("/forecast/generate", json={"location_id": pune["id"], "horizon_days": 14}, headers=h))
    print(f"{PUNE}: 10 days of sales -> {f['method']}: {f['reason']}")

print(f"\nseeded India demo: {EMAIL} / {PW}")
