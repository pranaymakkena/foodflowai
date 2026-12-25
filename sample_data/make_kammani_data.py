"""
Simulated sales for Kammani, a Telangana snack counter in Hyderabad (menu and prices from the shop's menu board).
    python sample_data/make_kammani_data.py
Writes sample_data/kammani/: item_sales.csv, meal_logs.csv, waste_log.csv, menu.json, events.json.
Dates are DD-MM-YYYY. ALL NUMBERS ARE SIMULATED: about 45 items sold a day on average (all dishes and add-ons
combined), with weekday, festival, weather, event, viral-post and bulk-order effects described below.

What drives a day's demand for one dish (expected plates, then gamma-Poisson noise, so small counts vary a lot):
  base share of 45 a day  x weekday  x growth trend  x season  x festival  x rain  x local event  x viral post
  - weekday: busiest Sunday (about 1.3x the average), quietest Monday/Tuesday (about 0.83x)
  - growth: a new shop, about 0.9x in January rising to 1.08x in December
  - season: summer lunches are slow (heat), winter evenings sell more hot snacks
  - festivals: Telangana's 2026 list. Sankranti eve and Bhogi: sarvapindi, garelu and bakshalu sell out as people
    buy festival snacks; Sankranti day itself is quiet (families at home). Ugadi: bakshalu (bobbattu) 3x. Bonalu,
    Vinayaka Chavithi and Bathukamma week: busier evenings. Dasara day and Shivaratri (fasting): quiet.
    Closed on Diwali.
  - rain (real NASA POWER rainfall for Hyderabad): hot fried snacks sell more, more orders go to delivery apps
  - local events within 1-3 km (college fest, IPL screening, Bathukamma at the colony ground, ...)
  - a food reel went viral on 26-09-2026: about 2x for a week, fading over two weeks
  - one-off bulk orders (office lunches, Ugadi and Diwali gift orders, a school event): known to nobody in advance
  - Sorakaya (bottle gourd) Sarvapindi sold out early on a few summer evenings when the gourd ran short
  - closed 03-06-2026 to 04-06-2026 (family function) and on Diwali, 08-11-2026
Waste: production ran about 12% over sales before FoodFlow AI (from 10-11-2026) and about 6% after.
"""
import csv
import json
import os
from datetime import date, timedelta

import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "kammani")
rng = np.random.default_rng(2026)

START = date(2026, 1, 1)
END = date.today() - timedelta(days=1)
GO_LIVE = date(2026, 11, 10)          # FoodFlow AI used from here: less over-production
TARGET_PER_DAY = 45.0
L, D = "lunch", "dinner"              # lunch 12-3 pm, evening snacks 4-9 pm

# name, category, price (Rs), share of the 45 a day, lunch share, serving grams, shelf life h, hot snack, kind
# kind: sarva (sarvapindi), fried, roti, baksha, gudaalu, addon
MENU = [
    ("Karimnagar Kaaram Sarvapindi", "Sarvapindi", 50, 4.5, 0.30, 150, 6, True, "sarva"),
    ("Ulligadda Sarvapindi", "Sarvapindi", 60, 6.0, 0.30, 160, 6, True, "sarva"),
    ("Sorakaya Sarvapindi", "Sarvapindi", 70, 4.5, 0.30, 170, 6, True, "sarva"),
    ("Jonna Sarvapindi", "Sarvapindi", 55, 2.5, 0.30, 150, 6, True, "sarva"),
    ("Kaaram Makka Garelu (5 pcs)", "Vadalu", 65, 5.0, 0.20, 150, 8, True, "fried"),
    ("Pappu Vadalu (5 pcs)", "Vadalu", 70, 3.0, 0.20, 150, 8, True, "fried"),
    ("Jonna Rotte (1 pc)", "Roti", 20, 3.5, 0.45, 80, 4, False, "roti"),
    ("Biyyam Pindi Rotte (1 pc)", "Roti", 20, 2.5, 0.45, 80, 4, False, "roti"),
    ("Ghee Bellam Baksha (1 pc)", "Bakshalu", 30, 4.0, 0.35, 70, 48, False, "baksha"),
    ("Ghee Sugar Baksha (1 pc)", "Bakshalu", 25, 2.0, 0.35, 70, 48, False, "baksha"),
    ("Makka Anumulu Gudaalu (100 g)", "Gudaalu", 30, 2.0, 0.35, 100, 8, False, "gudaalu"),
    ("Alshanda Gudaalu (100 g)", "Gudaalu", 30, 1.5, 0.35, 100, 8, False, "gudaalu"),
    ("Tomato Pudina Chutney (20 g)", "Add-ons", 10, 3.0, 0.35, 20, 24, False, "addon"),
    ("Paala Padiyam (25 g)", "Add-ons", 20, 1.0, 0.35, 25, 24, False, "addon"),
]
STARRED = {"Ulligadda Sarvapindi", "Sorakaya Sarvapindi", "Kaaram Makka Garelu (5 pcs)", "Ghee Bellam Baksha (1 pc)",
           "Tomato Pudina Chutney (20 g)"}       # marked with a star on the board: what the reel showed

# Ingredient: (unit, Rs per unit, supplier)
INGREDIENTS = {
    "Rice Flour": ("kg", 60, "Wholesale Market"), "Jowar Flour": ("kg", 70, "Wholesale Market"),
    "Maize Flour": ("kg", 60, "Wholesale Market"), "Maida": ("kg", 45, "Wholesale Market"),
    "Chana Dal": ("kg", 100, "Wholesale Market"), "Peanuts": ("kg", 140, "Wholesale Market"),
    "Onion": ("kg", 35, "Vegetable Market"), "Bottle Gourd (Sorakaya)": ("kg", 40, "Vegetable Market"),
    "Green Chilli": ("kg", 80, "Vegetable Market"), "Curry Leaves": ("kg", 100, "Vegetable Market"),
    "Tomato": ("kg", 30, "Vegetable Market"), "Mint (Pudina)": ("kg", 100, "Vegetable Market"),
    "Sweet Corn": ("kg", 80, "Vegetable Market"), "Coconut (grated)": ("kg", 80, "Vegetable Market"),
    "Red Chilli Powder": ("kg", 300, "Wholesale Market"), "Salt": ("kg", 20, "Wholesale Market"),
    "Cooking Oil": ("l", 150, "Wholesale Market"), "Jaggery": ("kg", 70, "Wholesale Market"),
    "Sugar": ("kg", 45, "Wholesale Market"), "Ghee": ("kg", 600, "Dairy"),
    "Field Beans (Anumulu)": ("kg", 120, "Wholesale Market"), "Cowpeas (Alasandalu)": ("kg", 110, "Wholesale Market"),
}
SARVA_BASE = [("Rice Flour", 110, "g"), ("Chana Dal", 12, "g"), ("Peanuts", 12, "g"), ("Curry Leaves", 2, "g"),
              ("Cooking Oil", 20, "ml"), ("Salt", 3, "g")]
RECIPES = {
    "Karimnagar Kaaram Sarvapindi": SARVA_BASE + [("Red Chilli Powder", 6, "g")],
    "Ulligadda Sarvapindi": SARVA_BASE + [("Onion", 40, "g"), ("Green Chilli", 5, "g")],
    "Sorakaya Sarvapindi": SARVA_BASE + [("Bottle Gourd (Sorakaya)", 60, "g"), ("Green Chilli", 5, "g")],
    "Jonna Sarvapindi": [("Jowar Flour", 110, "g"), ("Onion", 25, "g"), ("Chana Dal", 10, "g"), ("Green Chilli", 4, "g"),
                         ("Cooking Oil", 18, "ml"), ("Salt", 3, "g")],
    "Kaaram Makka Garelu (5 pcs)": [("Maize Flour", 120, "g"), ("Onion", 30, "g"), ("Green Chilli", 5, "g"),
                                     ("Red Chilli Powder", 3, "g"), ("Cooking Oil", 35, "ml"), ("Salt", 3, "g")],
    "Pappu Vadalu (5 pcs)": [("Chana Dal", 130, "g"), ("Onion", 30, "g"), ("Green Chilli", 5, "g"),
                              ("Curry Leaves", 2, "g"), ("Cooking Oil", 35, "ml"), ("Salt", 3, "g")],
    "Jonna Rotte (1 pc)": [("Jowar Flour", 80, "g"), ("Salt", 1, "g")],
    "Biyyam Pindi Rotte (1 pc)": [("Rice Flour", 80, "g"), ("Salt", 1, "g")],
    "Ghee Bellam Baksha (1 pc)": [("Maida", 35, "g"), ("Chana Dal", 25, "g"), ("Jaggery", 30, "g"), ("Ghee", 8, "g")],
    "Ghee Sugar Baksha (1 pc)": [("Maida", 35, "g"), ("Chana Dal", 25, "g"), ("Sugar", 28, "g"), ("Ghee", 8, "g")],
    "Makka Anumulu Gudaalu (100 g)": [("Sweet Corn", 50, "g"), ("Field Beans (Anumulu)", 45, "g"),
                                       ("Coconut (grated)", 8, "g"), ("Cooking Oil", 4, "ml"), ("Salt", 1, "g")],
    "Alshanda Gudaalu (100 g)": [("Cowpeas (Alasandalu)", 90, "g"), ("Coconut (grated)", 8, "g"),
                                  ("Cooking Oil", 4, "ml"), ("Salt", 1, "g")],
    "Tomato Pudina Chutney (20 g)": [("Tomato", 15, "g"), ("Mint (Pudina)", 3, "g"), ("Cooking Oil", 2, "ml"),
                                      ("Salt", 0.5, "g")],
    # Paala Padiyam: no recipe entered (the kitchen hasn't written one down yet), so it has plates but no ingredients
}


def cost_per_serving(name):
    total = 0.0
    for ing, qty, unit in RECIPES.get(name, []):
        _, price, _ = INGREDIENTS[ing]
        total += price * qty / 1000.0          # g -> kg and ml -> l are both /1000
    return round(total * 1.15, 2)              # plus gas, packaging and a little loss


WEEKDAY = np.array([0.85, 0.85, 0.90, 0.95, 1.05, 1.25, 1.35])
WEEKDAY = WEEKDAY / WEEKDAY.mean()
CLOSED = {date(2026, 6, 3): "Family function", date(2026, 6, 4): "Family function", date(2026, 11, 8): "Diwali"}


def d(s):
    return date.fromisoformat(s)


# (date) -> (all-dish multiplier, {kind: multiplier}, label). Kinds not listed use the all-dish multiplier.
FESTIVALS = {
    d("2026-01-01"): (1.2, {}, "New Year's Day"),
    d("2026-01-13"): (1.25, {"sarva": 1.6, "fried": 1.5, "baksha": 1.8}, "Bhogi eve: festival snack shopping"),
    d("2026-01-14"): (1.2, {"sarva": 1.5, "baksha": 1.5}, "Bhogi"),
    d("2026-01-15"): (0.7, {"baksha": 1.2}, "Sankranti (families eat at home)"),
    d("2026-01-16"): (0.8, {}, "Kanumu"),
    d("2026-01-26"): (1.15, {}, "Republic Day"),
    d("2026-02-15"): (0.65, {}, "Maha Shivaratri (fasting)"),
    d("2026-03-18"): (1.0, {"baksha": 2.5}, "Ugadi eve"),
    d("2026-03-19"): (0.8, {"baksha": 3.0}, "Ugadi (bobbattu day)"),
    d("2026-03-27"): (1.1, {}, "Sri Rama Navami"),
    d("2026-08-10"): (1.5, {}, "Bonalu"),
    d("2026-08-15"): (1.15, {}, "Independence Day"),
    d("2026-09-14"): (1.3, {"baksha": 1.6}, "Vinayaka Chavithi"),
    d("2026-10-18"): (1.6, {}, "Saddula Bathukamma"),
    d("2026-10-19"): (1.1, {}, "Maharnavami"),
    d("2026-10-20"): (0.6, {}, "Vijaya Dasami (families at home)"),
    d("2026-10-21"): (1.2, {}, "Day after Vijaya Dasami"),
    d("2026-11-07"): (1.4, {"baksha": 2.0}, "Diwali eve"),
    d("2026-12-24"): (1.1, {}, "Christmas Eve"),
    d("2026-12-25"): (1.1, {}, "Christmas"),
}
BATHUKAMMA = (d("2026-10-10"), d("2026-10-17"))      # the nine Bathukamma evenings before Saddula

# Local events (also entered on the Local events page): name, start, end, part of day, multiplier, attendance, km
EVENTS = [
    ("College fest at the engineering college", d("2026-02-20"), d("2026-02-21"), D, 1.35, 3000, 0.8, "festival"),
    ("IPL screening at the colony ground", d("2026-04-25"), d("2026-04-25"), D, 1.25, 800, 0.5, "sports"),
    ("Telangana food and crafts fair", d("2026-05-23"), d("2026-05-24"), "all_day", 1.2, 15000, 2.5, "festival"),
    ("Bathukamma celebration at the colony ground", d("2026-10-17"), d("2026-10-17"), D, 1.4, 1500, 0.4, "festival"),
    ("Christmas carnival at the nearby mall", d("2026-12-19"), d("2026-12-20"), "all_day", 1.15, 5000, 1.5, "community"),
]
UPCOMING_EVENTS = [
    ("New Year's Eve street party", d("2026-12-31"), d("2026-12-31"), D, None, 2000, 0.6, "community"),
    ("Sankranti muggulu (rangoli) contest in the colony", d("2027-01-14"), d("2027-01-14"), L, None, 400, 0.3, "community"),
]
VIRAL_START = d("2026-09-26")
# One-off bulk orders (parcel): date, part of day, {dish: plates}, who
BULK = [
    (d("2026-02-07"), L, {"Jonna Rotte (1 pc)": 30, "Tomato Pudina Chutney (20 g)": 20}, "Office lunch"),
    (d("2026-03-18"), D, {"Ghee Bellam Baksha (1 pc)": 40}, "Ugadi family order"),
    (d("2026-05-12"), D, {"Ulligadda Sarvapindi": 25}, "Housewarming"),
    (d("2026-06-29"), D, {"Pappu Vadalu (5 pcs)": 20, "Kaaram Makka Garelu (5 pcs)": 20}, "Office party"),
    (d("2026-08-09"), D, {"Sorakaya Sarvapindi": 30}, "Bonalu family gathering"),
    (d("2026-09-13"), L, {"Ghee Bellam Baksha (1 pc)": 50}, "Vinayaka Chavithi prasadam"),
    (d("2026-10-17"), D, {"Jonna Sarvapindi": 25, "Alshanda Gudaalu (100 g)": 25}, "Bathukamma group order"),
    (d("2026-11-06"), L, {"Ghee Sugar Baksha (1 pc)": 40}, "Diwali gift boxes"),
    (d("2026-12-18"), L, {"Kaaram Makka Garelu (5 pcs)": 30}, "School annual day"),
]


def load_rain():
    path = os.path.join(OUT, "hyderabad_weather.csv")
    rain = {}
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            dd, mm, yy = r["date"].split("-")
            rain[date(int(yy), int(mm), int(dd))] = float(r["precip_mm"] or 0)
    return rain


def expected(day, name, kind, share, lunch_share, rain_mm, k):
    """Expected plates (lunch, dinner) for one dish on one day, before noise and bulk orders."""
    n = (END - START).days or 1
    trend = 0.9 + 0.18 * k / n
    lunch_season = 0.8 if day.month in (4, 5) else 1.0                 # summer heat empties the counter at noon
    dinner_season = 1.08 if day.month in (12, 1) else 1.0              # winter evenings: hot snacks
    fest_all, fest_kind, _ = FESTIVALS.get(day, (1.0, {}, ""))
    fest = fest_kind.get(kind, fest_all)
    bathukamma_d = 1.2 if BATHUKAMMA[0] <= day <= BATHUKAMMA[1] else 1.0
    wet = rain_mm >= 2
    rain = (1 + min(rain_mm, 20) / 40) if (wet and kind in ("sarva", "fried")) else (0.95 if wet else 1.0)
    viral = 1.0
    if 0 <= (day - VIRAL_START).days < 21:
        t = (day - VIRAL_START).days
        viral = 1 + (1.2 if name in STARRED else 0.5) * np.exp(-t / 5)
    ev_l = ev_d = 1.0
    for _, s, e, part, mult, *_ in EVENTS:
        if s <= day <= e:
            if part in (L, "all_day"):
                ev_l *= mult
            if part in (D, "all_day"):
                ev_d *= mult
    base = share * WEEKDAY[day.weekday()] * trend * fest * rain * viral
    return (base * lunch_share * lunch_season * ev_l,
            base * (1 - lunch_share) * dinner_season * bathukamma_d * ev_d)


def noisy(mu, shape=4.0):
    """Gamma-Poisson (negative binomial): small counts vary more than Poisson, as they do at a small counter."""
    if mu <= 0:
        return 0
    return int(rng.poisson(rng.gamma(shape, mu / shape)))


def channel_split(qty, day, rain_mm):
    """(dine in, parcel, delivery) counts. Weekends eat in more; rain sends orders to delivery apps."""
    dine, parcel, dlv = 0.50, 0.40, 0.10
    if day.weekday() >= 5:
        dine, parcel = dine + 0.08, parcel - 0.08
    if rain_mm >= 2:
        dine, dlv = dine - 0.12, dlv + 0.12
    return rng.multinomial(qty, [dine, parcel, dlv])


def main():
    os.makedirs(OUT, exist_ok=True)
    rain = load_rain()
    days = [START + timedelta(days=i) for i in range((END - START).days + 1)]
    open_days = [x for x in days if x not in CLOSED]
    # Scale so the average open day sells TARGET_PER_DAY (bulk orders come on top, about +1 a day)
    raw = sum(sum(expected(x, n, kd, sh, ls, rain.get(x, 0.0), k))
              for k, x in enumerate(days) if x not in CLOSED for n, _, _, sh, ls, *_rest, kd in MENU)
    scale = (TARGET_PER_DAY - 2.4) * len(open_days) / raw   # add-ons following sarvapindi/rotte and bulk orders add ~2.4
    sorakaya_short = set(rng.choice([x for x in open_days if x.month in (4, 5, 6)], size=7, replace=False))

    sales, logs, waste = [], [], []
    for k, day in enumerate(days):
        if day in CLOSED:
            continue
        mm = rain.get(day, 0.0)
        sold = {}
        for name, cat, price, share, lunch_share, grams, shelf, hot, kind in MENU:
            el, ed = expected(day, name, kind, share * scale, lunch_share, mm, k)
            q = {L: noisy(el), D: noisy(ed)}
            if name == "Sorakaya Sarvapindi" and day in sorakaya_short:
                q[D] = min(q[D], 2)                  # bottle gourd ran out early in the evening
            sold[name] = q
        for b_day, part, items, _who in BULK:
            if b_day == day:
                for name, n in items.items():
                    sold[name][part] += n
        bulk_today = {(name, part): n for b_day, part, items, _ in BULK if b_day == day for name, n in items.items()}
        # Add-ons follow what they are eaten with
        for part in (L, D):
            sarva = sum(sold[n][part] for n, *_r in MENU if n.endswith("Sarvapindi"))
            rotte = sold["Jonna Rotte (1 pc)"][part] + sold["Biyyam Pindi Rotte (1 pc)"][part]
            sold["Tomato Pudina Chutney (20 g)"][part] = max(sold["Tomato Pudina Chutney (20 g)"][part],
                                                              int(rng.binomial(sarva + rotte, 0.18)))
            sold["Paala Padiyam (25 g)"][part] = max(sold["Paala Padiyam (25 g)"][part], int(rng.binomial(rotte, 0.12)))
        for name, cat, price, *_r in MENU:
            for part in (L, D):
                n = sold[name][part]
                if n <= 0:
                    continue
                bulk_n = min(bulk_today.get((name, part), 0), n)
                walk_in = n - bulk_n
                dine, parcel, dlv = channel_split(walk_in, day, mm)
                parcel += bulk_n
                for otype, src, cnt in (("Dine In", "", dine), ("Pick Up", "", parcel)):
                    if cnt > 0:
                        sales.append((day.isoformat(), name, part, int(cnt), round(cnt * price, 2), otype, src))
                for app, cnt in zip(("Swiggy", "Zomato"), rng.multinomial(int(dlv), [0.6, 0.4])):
                    if cnt > 0:
                        sales.append((day.isoformat(), name, part, int(cnt), round(cnt * price, 2), "Delivery", app))
        # Kitchen weights per meal period, and leftovers (the "before / after FoodFlow AI" effect)
        over = 0.12 if day < GO_LIVE else 0.06
        for part in (L, D):
            main_kg = side_kg = starch_kg = main_w = side_w = starch_w = 0.0
            for name, cat, price, share, ls, grams, shelf, hot, kind in MENU:
                n = sold[name][part]
                made = n * (1 + over * rng.uniform(0.6, 1.4)) if kind != "addon" else n
                kg_sold, kg_made = n * grams / 1000, made * grams / 1000
                if kind in ("sarva", "fried", "gudaalu"):
                    main_kg += kg_made; main_w += kg_made - kg_sold
                elif kind == "roti":
                    starch_kg += kg_made; starch_w += kg_made - kg_sold
                elif kind == "baksha":
                    side_kg += kg_made; side_w += kg_made - kg_sold
            covers = int(round(sum(sold[n][part] for n, *_r in MENU) / 1.5))
            if covers:
                logs.append((day.isoformat(), part, covers, round(main_kg, 2), round(side_kg, 2), round(starch_kg, 2),
                             round(main_w, 2), round(side_w, 2), round(starch_w, 2),
                             "TRUE" if day in FESTIVALS else "FALSE", "rainy" if mm >= 2 else "clear"))
        # Waste records for perishable dishes, the last four months (what staff logged on the Waste page)
        if day >= END - timedelta(days=120):
            for name, cat, price, share, ls, grams, shelf, hot, kind in MENU:
                if kind in ("addon", "baksha"):
                    continue
                n = sold[name][L] + sold[name][D]
                left = int(rng.binomial(n, over * 0.8)) if n else 0
                if left >= 1:
                    reason = "spoilage" if kind == "gudaalu" and rng.random() < 0.4 else "overproduction"
                    waste.append((day.isoformat(), name, left, round(left * grams / 1000, 3),
                                  round(left * cost_per_serving(name), 2), reason))

    def dmy(iso):
        return f"{iso[8:10]}-{iso[5:7]}-{iso[:4]}"

    def write(fname, header, rows, date_col=0):
        with open(os.path.join(OUT, fname), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(header)
            for r in rows:
                r = list(r)
                r[date_col] = dmy(r[date_col])
                w.writerow(r)

    write("item_sales.csv", ["Bill Date", "Item Name", "Meal Period", "Quantity", "Net Amount", "Order Type", "Order From"],
          [(a, b, c.title(), q, rv, t, f) for a, b, c, q, rv, t, f in sales])
    write("meal_logs.csv", ["date", "meal_type", "actual_count", "main_prepared_kg", "side_prepared_kg", "starch_prepared_kg",
                            "main_wasted_kg", "side_wasted_kg", "starch_wasted_kg", "is_holiday", "weather"], logs)
    write("waste_log.csv", ["waste_date", "item_name", "portions", "waste_kg", "waste_cost_inr", "reason"], waste)
    menu = [{"dish_name": n, "category": cat, "selling_price": price, "serving_size": grams, "shelf_life_hours": shelf,
             "cost_per_serving": cost_per_serving(n), "recipe": [{"ingredient": i, "quantity": q, "unit": u} for i, q, u in RECIPES.get(n, [])]}
            for n, cat, price, share, ls, grams, shelf, hot, kind in MENU]
    with open(os.path.join(OUT, "menu.json"), "w", encoding="utf-8") as fh:
        json.dump({"ingredients": {k: {"unit": u, "unit_cost": p, "supplier": s} for k, (u, p, s) in INGREDIENTS.items()},
                   "menu": menu}, fh, indent=1, ensure_ascii=False)
    with open(os.path.join(OUT, "events.json"), "w", encoding="utf-8") as fh:
        json.dump({
            "events": [{"name": n, "start_date": s.isoformat(), "end_date": e.isoformat(), "daypart": p,
                        "expected_attendance": a, "distance_km": km, "category": c}
                       for n, s, e, p, _m, a, km, c in EVENTS + UPCOMING_EVENTS],
            "closures": [{"date": x.isoformat(), "reason": r} for x, r in sorted(CLOSED.items())],
            "bulk_orders": [{"date": x.isoformat(), "daypart": p, "items": it, "who": w} for x, p, it, w in BULK],
        }, fh, indent=1, ensure_ascii=False)

    totals = {}
    for a, _b, _c, q, *_r in sales:
        totals[a] = totals.get(a, 0) + q
    vals = np.array(list(totals.values()))
    rev = sum(r[4] for r in sales)
    print(f"{START:%d-%m-%Y} to {END:%d-%m-%Y}: {len(vals)} open days | items a day: mean {vals.mean():.1f}, "
          f"median {np.median(vals):.0f}, min {vals.min()}, max {vals.max()} | revenue a day Rs {rev / len(vals):,.0f}")
    top = sorted(totals.items(), key=lambda kv: -kv[1])[:5]
    print("busiest days:", [(dmy(x), n) for x, n in top])
    print(f"wrote {len(sales)} sales rows, {len(logs)} meal logs, {len(waste)} waste records to {OUT}")


if __name__ == "__main__":
    main()
