"""
Profit intelligence: what each dish earns through each sales channel, menu engineering, and profitable offers.

Contribution per serving for channel c (before rent, salaries and other fixed costs):

    price_c        realized average price in channel c over the window (revenue / units), else the menu price.
                   The gap to the menu price is reported as discounts.
  - ingredients    recipe lines (not packaging) x yield and waste allowance x ingredient cost
                   (else the dish's cost_per_serving when it has no recipe)
  - packaging      packaging recipe lines, pickup and delivery-app orders only
  - commission     delivery_commission_pct of price for DELIVERY_3PD, pickup_fee_pct for PICKUP
  - card fees      card_fee_pct of price for DINE_IN and PICKUP (delivery apps collect payment themselves)
  - prep labor     prep_minutes_per_unit / 60 x labor_cost_per_hour
  - waste          dish waste cost in the window / servings sold in the window

Rates come from the organization's profit settings (owner-editable). Defaults are used until they are set, and
the response says which values are defaults.

Menu engineering (Kasavana-Smith): an item is popular when its share of units sold is at least 70% of an equal
share (0.7 / number of items), and profitable when its contribution per serving is at least the units-weighted
average. Star = popular + profitable, Plowhorse = popular only, Puzzle = profitable only, Dog = neither.

Offers: demand is assumed to respond to price with constant elasticity e (q = q0 x (price ratio)^e). e is learned
per dish from its own promotion days (realized price vs units) when there are enough, otherwise the setting's
default is used and the offer says it is an assumption. The best discount maximizes total contribution subject to
the owner's minimum margin and the servings the stock on hand can cover.
"""
import json
import math
from collections import defaultdict
from datetime import date, timedelta
from statistics import mean
from typing import Dict, Iterable, List, Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.channel_mix import CHANNELS, location_mix
from app.markets import market_code
from app.models.db_models import Ingredient, Inventory, ItemSale, Organization, WasteRecord
from app.requirements_calc import menu_items_for_location, per_serving_purchased
from app.units import convert

CHANNEL_LABEL = {"DINE_IN": "Dine-in", "PICKUP": "Pickup", "DELIVERY_3PD": "Delivery apps"}
TAKEOUT = ("PICKUP", "DELIVERY_3PD")

DEFAULT_SETTINGS = {
    "US": {"delivery_commission_pct": 25.0, "pickup_fee_pct": 0.0, "card_fee_pct": 2.9,
           "labor_cost_per_hour": 18.0, "min_margin_pct": 30.0, "default_elasticity": -2.0,
           "po_approval_limit": 500.0},
    "IN": {"delivery_commission_pct": 25.0, "pickup_fee_pct": 0.0, "card_fee_pct": 2.0,
           "labor_cost_per_hour": 120.0, "min_margin_pct": 30.0, "default_elasticity": -2.0,
           "po_approval_limit": 25000.0},
}
SETTING_LIMITS = {
    "delivery_commission_pct": (0, 60), "pickup_fee_pct": (0, 40), "card_fee_pct": (0, 10),
    "labor_cost_per_hour": (0, 10000), "min_margin_pct": (0, 90), "default_elasticity": (-5, -0.1),
    # Purchase orders up to this total can be approved by a manager; above it an owner or admin must approve
    "po_approval_limit": (0, 10_000_000),
}
DISCOUNT_STEPS = (0.05, 0.10, 0.15, 0.20, 0.25, 0.30)
SLOW_DAY_GAP = -0.15            # forecast at least 15% below a normal same weekday (last 4 weeks)
DATA_GAP = -0.60                # a bigger drop is treated as a data problem, not a slow day
MIN_PROMO_DAYS = 3              # promotion days needed before a dish's own price response is used
MENU_POPULARITY_FACTOR = 0.7


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

def get_settings(org: Organization) -> dict:
    market = market_code(org.country)
    defaults = DEFAULT_SETTINGS[market]
    try:
        saved = json.loads(org.profit_settings) if org.profit_settings else {}
    except (TypeError, ValueError):
        saved = {}
    values = {k: float(saved[k]) if k in saved and saved[k] is not None else v for k, v in defaults.items()}
    return {**values, "defaults_used": sorted(k for k in defaults if k not in saved or saved[k] is None),
            "market": market}


def clean_settings(data: dict) -> dict:
    out = {}
    for k, (lo, hi) in SETTING_LIMITS.items():
        if k in data and data[k] is not None:
            v = float(data[k])
            if not (lo <= v <= hi):
                raise ValueError(f"{k} must be between {lo} and {hi}")
            out[k] = v
    return out


# ---------------------------------------------------------------------------
# Pure calculations
# ---------------------------------------------------------------------------

def channel_economics(price: float, ingredients: float, packaging: float, labor: float, waste: float,
                      channel: str, s: dict) -> dict:
    """Per-serving cost lines and contribution for one channel."""
    commission = price * (s["delivery_commission_pct"] if channel == "DELIVERY_3PD"
                          else s["pickup_fee_pct"] if channel == "PICKUP" else 0.0) / 100.0
    card = price * s["card_fee_pct"] / 100.0 if channel in ("DINE_IN", "PICKUP") else 0.0
    pack = packaging if channel in TAKEOUT else 0.0
    contribution = price - ingredients - pack - commission - card - labor - waste
    return {"price": round(price, 2), "ingredients": round(ingredients, 2), "packaging": round(pack, 2),
            "commission": round(commission, 2), "card_fees": round(card, 2), "labor": round(labor, 2),
            "waste": round(waste, 2), "contribution": round(contribution, 2),
            "margin_pct": round(contribution / price * 100, 1) if price > 0 else None}


def classify_menu(items: List[dict]) -> Tuple[Dict[str, str], dict]:
    """items: [{name, units, contribution}] -> ({name: class}, thresholds). Items without a contribution are skipped."""
    rows = [i for i in items if i["units"] > 0 and i["contribution"] is not None]
    if len(rows) < 2:
        return {}, {}
    total = sum(i["units"] for i in rows)
    pop_cut = MENU_POPULARITY_FACTOR / len(rows)
    cm_cut = sum(i["units"] * i["contribution"] for i in rows) / total
    out = {}
    for i in rows:
        popular = i["units"] / total >= pop_cut
        profitable = i["contribution"] >= cm_cut
        out[i["name"]] = ("star" if popular and profitable else "plowhorse" if popular
                          else "puzzle" if profitable else "dog")
    return out, {"popularity_share": round(pop_cut, 4), "contribution": round(cm_cut, 2)}


MENU_ADVICE = {
    "star": "Keep it visible and consistent. Good dish to feature in offers.",
    "plowhorse": "Sells well but earns little. Review the recipe cost, portion or price.",
    "puzzle": "Earns well but sells little. Move it up the menu, rename it or feature it.",
    "dog": "Sells little and earns little. Consider replacing it or reworking it.",
}


def estimate_elasticity(days: Iterable[Tuple[bool, float, float]]) -> Optional[float]:
    """
    days: (on_promotion, units, revenue). Price response from promo days vs normal days:
    e = ln(promo units / normal units) / ln(promo price / normal price). None when not measurable.
    """
    promo = [(q, r) for p, q, r in days if p and q and r]
    normal = [(q, r) for p, q, r in days if not p and q and r]
    if len(promo) < MIN_PROMO_DAYS or len(normal) < MIN_PROMO_DAYS:
        return None
    pq, nq = mean(q for q, _ in promo), mean(q for q, _ in normal)
    pp = sum(r for _, r in promo) / sum(q for q, _ in promo)
    np_ = sum(r for _, r in normal) / sum(q for q, _ in normal)
    if np_ <= 0 or pp <= 0 or pp / np_ > 0.98 or pq <= 0 or nq <= 0:
        return None          # promos were not price cuts, so price response can't be read from them
    e = math.log(pq / nq) / math.log(pp / np_)
    return max(min(e, -0.3), -5.0)


def best_discount(price: float, base_qty: float, fixed_cost: float, pct_cost: float, elasticity: float,
                  min_margin_pct: float, stock_cap: Optional[float], sunk_cost: float = 0.0,
                  sunk_servings: Optional[float] = None) -> Optional[dict]:
    """
    Discount that maximizes total contribution. fixed_cost: per-serving cost that doesn't move with price;
    pct_cost: share of the price taken by commissions and card fees. Returns None when no discount helps.

    sunk_cost / sunk_servings: for stock that will be thrown away anyway, the extra orders made from it don't
    really cost that ingredient (up to sunk_servings extra orders), so that value is added back to the gain.
    The margin floor is still checked on the full cost.
    """
    if price <= 0 or base_qty <= 0:
        return None
    base_c = price * (1 - pct_cost) - fixed_cost
    base_total = base_qty * base_c
    best = None
    for d in DISCOUNT_STEPS:
        p = price * (1 - d)
        c = p * (1 - pct_cost) - fixed_cost
        if c <= 0 or c / p * 100 < min_margin_pct:
            continue
        q = base_qty * (1 - d) ** elasticity
        if stock_cap is not None:
            q = min(q, stock_cap)
        total = q * c
        extra = max(q - base_qty, 0.0)
        saved = sunk_cost * (min(extra, sunk_servings) if sunk_servings is not None else extra)
        gain = total - base_total + saved
        # Strictly better only: when the cap is reached, a deeper discount just gives money away
        if gain > 0.005 * max(base_total, 1) and (best is None or gain > best["gain"] + 0.01):
            best = {"discount_pct": round(d * 100), "price": round(p, 2), "orders": round(q, 1),
                    "contribution_per_order": round(c, 2), "total_contribution": round(total, 2),
                    "gain": round(gain, 2), "base_orders": round(base_qty, 1), "base_price": round(price, 2),
                    "base_contribution_per_order": round(base_c, 2), "base_total_contribution": round(base_total, 2),
                    "margin_pct": round(c / p * 100, 1), "stock_limited": stock_cap is not None and q >= stock_cap,
                    "waste_avoided": round(saved, 2)}
    return best


# ---------------------------------------------------------------------------
# Database-backed views
# ---------------------------------------------------------------------------

def _dish_costs(db: Session, org_id: int, mi, s: dict, ing_cache: dict) -> dict:
    """Per-serving ingredient and packaging cost from the recipe; falls back to cost_per_serving."""
    ingredients = packaging = 0.0
    issues = []
    lines = 0
    for r in mi.recipes or []:
        key = r.ingredient_id or (r.ingredient_name or "").strip().lower()
        if key not in ing_cache:
            q = db.query(Ingredient).filter(Ingredient.organization_id == org_id)
            ing_cache[key] = (q.filter(Ingredient.id == r.ingredient_id).first() if r.ingredient_id else
                              q.filter(func.lower(Ingredient.name) == (r.ingredient_name or "").strip().lower()).first())
        ing = ing_cache[key]
        if ing is None:
            issues.append(f"{r.ingredient_name} is not in the ingredient list")
            continue
        qty = convert(per_serving_purchased(r), r.unit, ing.unit)
        if qty is None:
            issues.append(f"{ing.name}: recipe unit '{r.unit}' can't be converted to '{ing.unit}'")
            continue
        cost = qty * (ing.unit_cost or 0.0)
        lines += 1
        if ing.is_packaging:
            packaging += cost
        else:
            ingredients += cost
    if lines == 0 or ingredients == 0:
        source = "menu" if mi.cost_per_serving else "missing"
        ingredients = float(mi.cost_per_serving or 0.0)
    else:
        source = "recipe"
    labor = (mi.prep_minutes_per_unit or 0.0) / 60.0 * s["labor_cost_per_hour"]
    return {"ingredients": ingredients, "packaging": packaging, "labor": labor, "cost_source": source,
            "issues": issues}


def dish_profitability(db: Session, org: Organization, location_id: int, start: date, end: date) -> dict:
    s = get_settings(org)
    org_id = org.id
    menu = menu_items_for_location(db, org_id, location_id)
    sales = db.query(ItemSale.menu_item_name, ItemSale.channel, func.sum(ItemSale.quantity),
                     func.sum(ItemSale.revenue)).filter(
        ItemSale.organization_id == org_id, ItemSale.location_id == location_id,
        ItemSale.sale_date >= start, ItemSale.sale_date <= end,
    ).group_by(ItemSale.menu_item_name, ItemSale.channel).all()
    per = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0, 0]))       # dish -> channel -> [units, revenue, rows w/ rev]
    names = {}
    for name, ch, q, r in sales:
        k = (name or "").strip().lower()
        names.setdefault(k, (name or "").strip())
        row = per[k][(ch or "ALL").upper()]
        row[0] += float(q or 0)
        if r is not None:
            row[1] += float(r)
            row[2] += 1
    waste = defaultdict(float)
    for name, cost in db.query(WasteRecord.item_name, func.sum(WasteRecord.waste_cost)).filter(
            WasteRecord.organization_id == org_id, WasteRecord.location_id == location_id,
            WasteRecord.item_type == "menu_item", WasteRecord.waste_date >= start, WasteRecord.waste_date <= end,
    ).group_by(WasteRecord.item_name).all():
        waste[(name or "").strip().lower()] += float(cost or 0)
    mix = location_mix(db, org_id, location_id, end)
    store_shares = mix["location"]["shares"] if mix.get("available") else None

    ing_cache: dict = {}
    dishes = []
    for key in sorted(set(menu) | set(per)):
        mi = menu.get(key)
        chans = per.get(key, {})
        units = sum(v[0] for v in chans.values())
        revenue = sum(v[1] for v in chans.values())
        list_price = float(mi.selling_price) if mi and mi.selling_price else None
        if mi is None and units == 0:
            continue
        costs = _dish_costs(db, org_id, mi, s, ing_cache) if mi else {
            "ingredients": 0.0, "packaging": 0.0, "labor": 0.0, "cost_source": "missing",
            "issues": ["Not on the menu, so FoodFlow AI has no cost for it"]}
        waste_per = waste.get(key, 0.0) / units if units else 0.0

        # Units by channel: tagged sales as recorded; untagged (ALL) sales split by the item's mix, else the store's,
        # else counted as dine-in (and reported as assumed).
        item_mix = (mix["items"].get(key) or {}).get("shares") if mix.get("available") else None
        shares = item_mix or store_shares
        ch_units = {c: chans.get(c, [0, 0, 0])[0] for c in CHANNELS}
        unsplit = chans.get("ALL", [0, 0, 0])[0]
        basis = "recorded"
        if unsplit:
            if shares:
                for c in CHANNELS:
                    ch_units[c] += unsplit * shares[c]
                basis = "recorded + channel mix" if any(chans.get(c) for c in CHANNELS) else "channel mix"
            else:
                ch_units["DINE_IN"] += unsplit
                basis = "assumed dine-in"
        avg_price = revenue / sum(v[0] for v in chans.values() if v[2]) if revenue and any(v[2] for v in chans.values()) else None
        base_price = avg_price or list_price or 0.0

        econ = {}
        for c in CHANNELS:
            u, r, has = chans.get(c, [0, 0, 0])
            price = (r / u) if has and u and r else base_price
            econ[c] = {**channel_economics(price, costs["ingredients"], costs["packaging"], costs["labor"], waste_per, c, s),
                       "units": round(ch_units[c], 1), "label": CHANNEL_LABEL[c]}
        total_units = sum(ch_units.values())
        total_contribution = sum(econ[c]["contribution"] * ch_units[c] for c in CHANNELS)
        per_serving = total_contribution / total_units if total_units else econ["DINE_IN"]["contribution"]
        discounts = (list_price - avg_price) * units if list_price and avg_price and avg_price < list_price else 0.0
        dishes.append({
            "dish": mi.dish_name if mi else names.get(key, key), "menu_item_id": mi.id if mi else None,
            "category": mi.category if mi else None, "units": round(units, 1), "revenue": round(revenue, 2),
            "list_price": list_price, "avg_price": round(avg_price, 2) if avg_price else None,
            "discounts": round(discounts, 2),
            "ingredient_cost": round(costs["ingredients"], 2), "packaging_cost": round(costs["packaging"], 2),
            "labor_cost": round(costs["labor"], 2), "waste_per_serving": round(waste_per, 2),
            "cost_source": costs["cost_source"], "issues": costs["issues"],
            "contribution_per_serving": round(per_serving, 2) if base_price else None,
            "margin_pct": round(per_serving / base_price * 100, 1) if base_price else None,
            "total_contribution": round(total_contribution, 2),
            "food_cost_pct": round(costs["ingredients"] / base_price * 100, 1) if base_price else None,
            "channel_basis": basis, "channels": econ,
        })

    # A dish with no cost can't be judged: it gets no class and stays out of the margin totals
    for d in dishes:
        if d["cost_source"] == "missing":
            d["contribution_per_serving"] = d["margin_pct"] = d["food_cost_pct"] = None
    classes, thresholds = classify_menu([{"name": d["dish"], "units": d["units"],
                                          "contribution": d["contribution_per_serving"]} for d in dishes])
    for d in dishes:
        d["menu_class"] = classes.get(d["dish"])
        d["menu_advice"] = MENU_ADVICE.get(d["menu_class"])
    dishes.sort(key=lambda d: -(d["total_contribution"] or 0))

    # Channel summary
    channels = []
    for c in CHANNELS:
        known = [d for d in dishes if d["cost_source"] != "missing"]
        u = sum(d["channels"][c]["units"] for d in known)
        rev = sum(d["channels"][c]["units"] * d["channels"][c]["price"] for d in known)
        con = sum(d["channels"][c]["units"] * d["channels"][c]["contribution"] for d in known)
        channels.append({"channel": c, "label": CHANNEL_LABEL[c], "units": round(u, 1), "revenue": round(rev, 2),
                         "contribution": round(con, 2), "contribution_per_order": round(con / u, 2) if u else None,
                         "margin_pct": round(con / rev * 100, 1) if rev else None})
    costed = [d for d in dishes if d["cost_source"] != "missing"]
    total_rev = sum(d["revenue"] for d in dishes)
    costed_rev = sum(d["revenue"] for d in costed)
    total_con = sum(d["total_contribution"] for d in costed)
    food = sum(d["ingredient_cost"] * d["units"] for d in costed)
    return {
        "location_id": location_id, "from": start.isoformat(), "to": end.isoformat(), "settings": s,
        "totals": {"units": round(sum(d["units"] for d in dishes), 1), "revenue": round(total_rev, 2),
                   "contribution": round(total_con, 2), "costed_revenue": round(costed_rev, 2),
                   "margin_pct": round(total_con / costed_rev * 100, 1) if costed_rev else None,
                   "food_cost_pct": round(food / costed_rev * 100, 1) if costed_rev else None,
                   "discounts": round(sum(d["discounts"] for d in dishes), 2),
                   "dishes_missing_cost": sum(1 for d in dishes if d["cost_source"] == "missing")},
        "menu_thresholds": thresholds, "channels": channels, "dishes": dishes,
        "channel_data": "recorded" if mix.get("available") else "none",
    }


def stock_cap_servings(db: Session, org_id: int, location_id: int, mi) -> Optional[float]:
    """How many servings the stock on hand can make (the scarcest recipe ingredient). None = unknown."""
    if not mi or not mi.recipes:
        return None
    inv = {i.ingredient_id: i.current_stock for i in db.query(Inventory).filter(
        Inventory.organization_id == org_id, Inventory.location_id == location_id).all()}
    caps = []
    for r in mi.recipes:
        ing = db.query(Ingredient).filter(Ingredient.organization_id == org_id, Ingredient.id == r.ingredient_id).first() \
            if r.ingredient_id else None
        if not ing or ing.is_packaging or ing.id not in inv or inv[ing.id] is None:
            continue
        per = convert(per_serving_purchased(r), r.unit, ing.unit)
        if per and per > 0:
            caps.append(inv[ing.id] / per)
    return min(caps) if caps else None


def dish_elasticities(db: Session, org_id: int, location_id: int, end: date, days: int = 180) -> Dict[str, float]:
    rows = db.query(ItemSale.menu_item_name, ItemSale.sale_date, ItemSale.on_promotion,
                    func.sum(ItemSale.quantity), func.sum(ItemSale.revenue)).filter(
        ItemSale.organization_id == org_id, ItemSale.location_id == location_id,
        ItemSale.sale_date > end - timedelta(days=days), ItemSale.sale_date <= end,
    ).group_by(ItemSale.menu_item_name, ItemSale.sale_date, ItemSale.on_promotion).all()
    per = defaultdict(list)
    for name, _, promo, q, r in rows:
        if r is not None:
            per[(name or "").strip().lower()].append((bool(promo), float(q or 0), float(r)))
    out = {}
    for k, v in per.items():
        e = estimate_elasticity(v)
        if e is not None:
            out[k] = e
    return out
