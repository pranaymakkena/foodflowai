"""
Generate realistic CSV test data for a 3-location Indian restaurant chain ("Spice Route Kitchens").

    python sample_data/make_indian_data.py

Writes to sample_data/indian_restaurant/. Dates end yesterday. All numbers are SIMULATED (weekday, festival,
monsoon and daypart patterns plus noise). Do not present them as real results.

Dish names, recipes and ingredient names come from the app's Indian starter menu
(backend/app/starter_packs.py), so after "Add Indian dishes" the imported sales line up with real recipes and
purchasing works from day one.
"""
import csv
import re
import os
import sys
from datetime import date, timedelta

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
from app.in_holidays_data import INDIA_HOLIDAYS          # noqa: E402
from app.starter_packs import INDIA_DISHES, INGREDIENT_UNITS  # noqa: E402

OUT = os.path.join(ROOT, "sample_data", "indian_restaurant")
DAYS = 150
rng = np.random.default_rng(2027)
END = date.today() - timedelta(days=1)
START = END - timedelta(days=DAYS - 1)
KG_PER_LB = 0.45359237

DISH = {d[1]: d for d in INDIA_DISHES}
# dish name -> (units/day at a scale-1.0 store, {daypart: share})
B, L, D = "breakfast", "lunch", "dinner"
MENU = {
    "Masala Dosa": (70, {B: .55, L: .20, D: .25}),
    "Idli (2 pcs)": (60, {B: .70, L: .10, D: .20}),
    "Medu Vada (2 pcs)": (40, {B: .65, L: .15, D: .20}),
    "Masala Chai": (150, {B: .40, L: .25, D: .35}),
    "Samosa (2 pcs)": (45, {B: .10, L: .35, D: .55}),
    "Chicken Biryani": (85, {L: .45, D: .55}),
    "Veg Biryani": (35, {L: .50, D: .50}),
    "Butter Chicken": (40, {L: .35, D: .65}),
    "Paneer Butter Masala": (45, {L: .40, D: .60}),
    "Dal Makhani": (38, {L: .45, D: .55}),
    "Butter Naan": (140, {L: .30, D: .70}),
    "Tandoori Roti": (90, {L: .40, D: .60}),
    "Chole Bhature": (30, {B: .20, L: .50, D: .30}),
    "Veg Thali": (55, {L: .75, D: .25}),
    "Gulab Jamun (2 pcs)": (30, {L: .35, D: .65}),
    "Sweet Lassi": (35, {L: .55, D: .45}),
}
assert set(MENU) <= set(DISH), set(MENU) - set(DISH)
# Cooked weight per plate (kg) and which kitchen bucket it counts toward on the meal log. Drinks are not weighed.
PLATE_KG = {
    "Chicken Biryani": (0.35, "main"), "Veg Biryani": (0.35, "main"), "Butter Chicken": (0.25, "main"),
    "Paneer Butter Masala": (0.25, "main"), "Dal Makhani": (0.25, "main"), "Veg Thali": (0.6, "main"),
    "Chole Bhature": (0.3, "main"), "Butter Naan": (0.1, "starch"), "Tandoori Roti": (0.07, "starch"),
    "Masala Dosa": (0.25, "starch"), "Idli (2 pcs)": (0.15, "starch"), "Medu Vada (2 pcs)": (0.12, "side"),
    "Samosa (2 pcs)": (0.12, "side"), "Gulab Jamun (2 pcs)": (0.08, "side"),
}
BREAKFAST_ITEMS = {"Masala Dosa", "Idli (2 pcs)", "Medu Vada (2 pcs)", "Chole Bhature"}
BIRYANI = {"Chicken Biryani", "Veg Biryani"}
WEEKDAY = [0.85, 0.85, 0.90, 0.95, 1.10, 1.35, 1.40]          # Mon..Sun
LOCATIONS = [  # file tag, name, city, scale, biryani boost, header style
    ("bengaluru", "Bengaluru - Indiranagar", "Bengaluru", 1.2, 1.0, "plain"),
    ("hyderabad", "Hyderabad - Gachibowli", "Hyderabad", 1.0, 1.45, "billing"),   # billing-software headers
    ("chennai", "Chennai - T. Nagar", "Chennai", 0.8, 0.9, "plain"),
]
# Typical wholesale prices (₹ per kg / litre / piece), supplier and lead time in days
PRICES = {
    "Basmati Rice": 110, "Chicken (bone-in)": 220, "Chicken (boneless)": 320, "Mutton": 750, "Paneer": 340,
    "Onion": 35, "Tomato": 30, "Potato": 30, "Mixed Vegetables": 50, "Spinach": 40, "Capsicum": 60, "Green Peas": 80,
    "Curd (Yogurt)": 70, "Milk": 56, "Cream": 220, "Butter": 520, "Ghee": 600, "Cooking Oil": 150,
    "Ginger-Garlic Paste": 150, "Garam Masala": 600, "Biryani Masala": 700, "Chole Masala": 600,
    "Pav Bhaji Masala": 600, "Sambar Masala": 400, "Tandoori Masala": 600, "Maida (Refined Flour)": 45,
    "Atta (Wheat Flour)": 40, "Besan (Gram Flour)": 90, "Corn Flour": 80, "Sugar": 45, "Black Lentils (Urad)": 130,
    "Toor Dal": 150, "Chickpeas (Chole)": 100, "Rajma": 140, "Dosa Batter": 60, "Idli Batter": 60, "Pav (Bun)": 4,
    "Egg": 6, "Puri Shells": 1, "Noodles": 120, "Soy Sauce": 200, "Tamarind": 150, "Mint Leaves": 100,
    "Cashew Nuts": 900, "Khoya (Mawa)": 400, "Tea Leaves": 400, "Mango Pulp": 180, "Pistachios": 1600,
    "Jeera (Cumin)": 400,
}
FRESH = {"Onion", "Tomato", "Potato", "Mixed Vegetables", "Spinach", "Capsicum", "Green Peas", "Mint Leaves"}
DAIRY = {"Curd (Yogurt)", "Milk", "Cream", "Butter", "Ghee", "Paneer", "Khoya (Mawa)"}
MEAT = {"Chicken (bone-in)", "Chicken (boneless)", "Mutton", "Egg"}


def supplier(ing):
    if ing in FRESH:
        return "Vegetable Mandi", 1
    if ing in DAIRY:
        return "Dairy Supplier", 1
    if ing in MEAT:
        return "Meat Supplier", 1
    if ing in ("Dosa Batter", "Idli Batter"):
        return "Batter Supplier", 1
    return "Wholesale Market", 3


LOW_STOCK = {"bengaluru": {"Paneer", "Basmati Rice"}, "hyderabad": {"Chicken (bone-in)"}, "chennai": {"Dosa Batter", "Milk"}}


def day_factor(d):
    """(multiplier, holiday_name or '')."""
    name = INDIA_HOLIDAYS.get(d.year, {}).get(d.isoformat(), "")
    nxt = INDIA_HOLIDAYS.get(d.year, {}).get((d + timedelta(days=1)).isoformat(), "")
    if "Diwali" in nxt:
        return 1.25, "Diwali eve"
    if not name:
        return 1.0, ""
    if "Diwali" in name:
        return 0.65, name          # families eat at home
    if name == "Holi":
        return 0.70, name
    if "Eid" in name:
        return 1.30, name
    if name == "New Year's Eve":
        return 1.50, name
    if name in ("Independence Day", "Republic Day", "Dussehra", "Mahatma Gandhi's Birthday", "Christmas"):
        return 1.20, name
    return 1.10, name


def monsoon_rain(d):
    return rng.random() < (0.40 if 6 <= d.month <= 9 else 0.08)


ISO_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def dmy(value):
    """'2026-11-05' -> '05-11-2026' (the date format used in FoodFlow AI files); anything else unchanged."""
    return f"{value[8:10]}-{value[5:7]}-{value[:4]}" if isinstance(value, str) and ISO_DAY.match(value) else value


def write(name, header, rows):
    rows = [[dmy(v) for v in r] for r in rows]
    path = os.path.join(OUT, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def to_stock_unit(qty, unit, ing):
    stock = INGREDIENT_UNITS[ing]
    return qty / 1000 if unit in ("g", "ml") and stock in ("kg", "l") else qty


def build(scale, biryani_boost):
    sales, logs = [], []
    usage = {}
    for k in range(DAYS):
        d = START + timedelta(days=k)
        mult, holiday = day_factor(d)
        rainy = monsoon_rain(d)
        weather = "rainy" if rainy else ("cloudy" if rng.random() < 0.25 else "clear")
        trend = 1 + 0.0005 * k
        dine_rain = 0.92 if rainy else 1.0          # fewer walk-ins in heavy rain
        totals = {B: 0, L: 0, D: 0}
        kg = {B: {"main": 0.0, "side": 0.0, "starch": 0.0}, L: {"main": 0.0, "side": 0.0, "starch": 0.0},
              D: {"main": 0.0, "side": 0.0, "starch": 0.0}}
        for name, (base, split) in MENU.items():
            m = mult * (1.35 if holiday.startswith("Eid") and name in BIRYANI else 1.0)
            wk = WEEKDAY[d.weekday()] * (1.15 if d.weekday() == 6 and name in BREAKFAST_ITEMS else 1.0)
            boost = biryani_boost if name in BIRYANI else 1.0
            mean = base * scale * boost * wk * m * trend * dine_rain
            day_qty = max(0, rng.normal(mean, mean * 0.10))
            price = DISH[name][3]
            for part, share in split.items():
                q = int(round(day_qty * share * rng.uniform(0.9, 1.1)))
                if q <= 0:
                    continue
                sales.append((d.isoformat(), name, part, q, round(q * price, 2)))
                totals[part] += q
                if name in PLATE_KG:
                    w_kg, bucket = PLATE_KG[name]
                    kg[part][bucket] += q * w_kg * rng.uniform(1.03, 1.10)   # a little over-prepared
            if k >= DAYS - 28:
                for ing, qty, unit in DISH[name][4]:
                    usage[ing] = usage.get(ing, 0) + to_stock_unit(qty, unit, ing) * day_qty / 28
        # Meal-period covers and kitchen weights (kg). Waste falls slowly over the period (the "after" effect).
        improve = 1.0 - 0.35 * k / DAYS
        for meal, plates in totals.items():
            if not plates:
                continue
            covers = int(plates * rng.uniform(0.55, 0.65))
            main_kg, side_kg, starch_kg = (round(kg[meal][b], 1) for b in ("main", "side", "starch"))
            w = 0.07 * improve * rng.uniform(0.7, 1.3) * (1.4 if holiday and mult < 1 else 1.0)
            logs.append((d.isoformat(), meal, covers, main_kg, side_kg, starch_kg,
                         round(main_kg * w, 2), round(side_kg * w * 1.2, 2), round(starch_kg * w * 0.8, 2),
                         "TRUE" if holiday else "FALSE", weather))
    return sales, logs, usage


# Order type (offline: dine-in, counter parcel; online: delivery apps). Shares of a meal period's plates,
# (dine in, pick up, delivery): breakfast is mostly eaten in, dinner is close to half delivery.
CHANNEL_BASE = {B: (0.72, 0.20, 0.08), L: (0.52, 0.16, 0.32), D: (0.46, 0.10, 0.44)}
CITY_ONLINE = {"bengaluru": 0.06, "hyderabad": 0.02, "chennai": -0.04, "pune": 0.03}   # extra delivery share
ORDER_TYPES = ("Dine In", "Pick Up", "Delivery")
DELIVERY_APPS = (("Zomato", 0.55), ("Swiggy", 0.45))


def channel_shares(d, part, tag, rainy):
    """(dine in, pick up, delivery) shares for one meal period: weekends eat in more, rain orders in more."""
    dine, pick, dlv = CHANNEL_BASE.get(part, CHANNEL_BASE[L])
    shift = CITY_ONLINE.get(tag, 0.0) + (0.10 if rainy else 0.0) - (0.08 if d.weekday() >= 5 else 0.0)
    shift = min(max(shift, -dlv + 0.02), dine - 0.05)
    dine, dlv = dine - shift, dlv + shift
    total = dine + pick + dlv
    return dine / total, pick / total, dlv / total


def split_by_channel(sales, tag):
    """(date, dish, daypart, qty, revenue) -> one row per order type (and delivery app); totals are unchanged."""
    out = []
    for d_iso, name, part, q, rev in sales:
        d = date.fromisoformat(d_iso)
        counts = rng.multinomial(q, channel_shares(d, part, tag, monsoon_rain(d)))
        price = rev / q if q else 0.0
        for order_type, n in zip(ORDER_TYPES, counts):
            if n <= 0:
                continue
            if order_type != "Delivery":
                out.append((d_iso, name, part, int(n), round(n * price, 2), order_type, ""))
                continue
            for (app, _), m in zip(DELIVERY_APPS, rng.multinomial(int(n), [s for _, s in DELIVERY_APPS])):
                if m > 0:
                    out.append((d_iso, name, part, int(m), round(m * price, 2), order_type, app))
    return out


def main():
    write("menu.csv", ["dish_name", "category", "selling_price", "cost_per_serving", "serving_size"],
          [(n, DISH[n][2], DISH[n][3], "", "") for n in MENU])
    for tag, loc_name, city, scale, boost, style in LOCATIONS:
        sales, logs, usage = build(scale, boost)
        tagged = split_by_channel(sales, tag)
        if style == "billing":
            write(f"item_sales_{tag}.csv", ["Bill Date", "Item Name", "Meal Period", "Quantity", "Net Amount",
                                            "Order Type", "Order From"],
                  [(d, n, p.title(), q, r, t, f) for d, n, p, q, r, t, f in tagged])
        else:
            write(f"item_sales_{tag}.csv", ["date", "menu_item", "daypart", "quantity", "revenue", "order_type",
                                            "order_from"], tagged)
        write(f"meal_logs_{tag}.csv",
              ["date", "meal_type", "actual_count", "main_prepared_kg", "side_prepared_kg", "starch_prepared_kg",
               "main_wasted_kg", "side_wasted_kg", "starch_wasted_kg", "is_holiday", "weather"], logs)
        inv = []
        for ing in sorted(usage):
            use = usage[ing]
            sup, lead = supplier(ing)
            reorder = use * (lead + 1.5)
            stock = reorder * rng.uniform(0.3, 0.75) if ing in LOW_STOCK[tag] else use * rng.uniform(lead + 2, lead + 6)
            digits = 0 if INGREDIENT_UNITS[ing] == "each" else 2
            inv.append((ing, INGREDIENT_UNITS[ing], round(stock, digits), round(reorder, digits), round(use, 3),
                        PRICES[ing], sup))
        write(f"inventory_{tag}.csv",
              ["name", "unit", "current_stock", "reorder_level", "avg_daily_usage", "unit_cost", "supplier"], inv)
        # Waste log for manual entry on the Waste page (no waste CSV import). 75 days, falling over time.
        reasons = [("overproduction", "Chicken Biryani", "menu_item", 2.2), ("overproduction", "Butter Naan", "menu_item", 0.8),
                   ("overproduction", "Dosa Batter", "ingredient", 1.6), ("spoilage", "Paneer", "ingredient", 0.6),
                   ("expiration", "Milk", "ingredient", 2.0), ("spoilage", "Mint Leaves", "ingredient", 0.3),
                   ("prep_error", "Basmati Rice", "ingredient", 1.2), ("storage", "Tomato", "ingredient", 1.5),
                   ("customer_return", "Paneer Butter Masala", "menu_item", 0.4)]
        waste = []
        for k in range(75):
            d = END - timedelta(days=k)
            level = 0.6 + 0.6 * k / 75          # older days had more waste
            for reason, item, kind, kg in reasons:
                if rng.random() < 0.35:
                    q = round(kg * 2.5 * rng.uniform(0.6, 1.5) * scale * level, 2)
                    if kind == "ingredient":
                        cost = q * PRICES[item]
                    else:
                        # ~350 g plate at ~35% food cost: food cost per kg ≈ the plate's menu price
                        cost = q * DISH[item][3]
                    waste.append((d.isoformat(), loc_name, item, kind, q, round(cost, 2), reason, ""))
        write(f"manual_entry/waste_log_{tag}.csv",
              ["waste_date", "location", "item_name", "item_type", "waste_kg", "waste_cost_inr", "reason", "notes"], waste)
    print("done:", OUT, "|", START, "to", END)


if __name__ == "__main__":
    main()
