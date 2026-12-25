"""
Stockout-aware demand cleaning, run before the forecast model is trained.

Recorded sales understate demand when an item ran out: the POS shows what was sold, not what guests wanted.
Training on those days teaches the model to under-forecast exactly the items that sell out. This module finds
those days and replaces the recorded quantity with an estimate of true demand, flagged was_imputed=True.

Grain: date × daypart × item. For each cell:

  expected = median of the item's quantity in the same daypart on its last 4 same-weekday open days
             (needs at least 2 of them; otherwise nothing is imputed)

  1. ingredient_stockout: an ingredient in the item's recipe hit zero that day (a stock count of 0, or the
     running stock balance reached 0) and the item sold < 60% of expected. Imputed up to expected.
  2. hourly_sellout: hourly POS sales exist, the item's last sale came at least 2 hours before the location's
     last sale in that daypart, and it sold < 60% of expected.
  3. zero_sale_anomaly (no stock signal): sold 0 while other items sold in that daypart, expected >= 5,
     the item sold on >= 3 of its last 4 same weekdays, and the zero streak is <= 3 open days long
     (a longer streak more likely means the item came off the menu). Imputed up to expected.

When hourly sales exist for a stockout day, the estimate is sold ÷ (share of the daypart's demand that normally
happens up to the last sale hour), using the item's own hourly curve (or a triangular curve when it has fewer
than 20 hourly units), capped at 2 × expected. The curve is only used when at least 25% of the daypart had passed.

Recorded quantities are kept in raw_quantity so prices (revenue ÷ units) stay correct.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Dict, List, Optional, Set, Tuple

import numpy as np
import pandas as pd

# Local-time windows [start_hour, end_hour) for each daypart. late_night runs past midnight.
# Shared with app.demand_adjust (intraday nowcast); kept here so the ML package has no database imports.
DAYPART_WINDOWS = {
    "breakfast": (7, 11),
    "lunch": (11, 15),
    "dinner": (17, 22),
    "late_night": (22, 26),
    "all_day": (10, 22),
}

SHORTFALL_RATIO = 0.60          # sold below this share of expected counts as a shortfall
MIN_EXPECTED_FOR_ANOMALY = 5.0  # don't call a zero an anomaly for items that sell a handful
MIN_RECENT_SELLING_DAYS = 3     # of the last 4 same weekdays
MAX_ZERO_STREAK = 3             # open days in a row
MIN_HOURLY_UNITS_FOR_CURVE = 20
MIN_FRACTION_ELAPSED = 0.25
HOURLY_CAP = 2.0                # × expected
SELLOUT_GAP_HOURS = 2


@dataclass
class CleaningResult:
    sales: pd.DataFrame                       # cleaned rows: + raw_quantity, was_imputed
    records: List[dict] = field(default_factory=list)

    def imputed_cells(self) -> Set[Tuple[date, str]]:
        return {(r["sale_date"], r["menu_item_name"]) for r in self.records}


# ---------------------------------------------------------------------------
# Hourly helpers
# ---------------------------------------------------------------------------

def hour_to_daypart(h: int) -> str:
    """Daypart of a local clock hour, as POS syncs label item_sales rows (app.integrations.square uses this)."""
    if h < 11:
        return "breakfast"
    if h < 16:
        return "lunch"
    if h < 22:
        return "dinner"
    return "late_night"


def daypart_hours(daypart: str) -> List[int]:
    """Clock hours (0-23) that POS syncs file under a daypart, in clock order."""
    if daypart == "all_day":
        start, end = DAYPART_WINDOWS["all_day"]
        return list(range(start, end))
    return [h for h in range(24) if hour_to_daypart(h) == daypart]


def _order(daypart: str, hour: int) -> int:
    return hour


def _triangular(n: int) -> np.ndarray:
    return np.array([float(min(i + 1, n - i)) for i in range(n)])


class HourlyBook:
    """Hourly sales lookups for one location."""

    def __init__(self, hourly: Optional[pd.DataFrame]):
        self.empty = hourly is None or hourly.empty
        if self.empty:
            return
        h = hourly.copy()
        h["sale_date"] = pd.to_datetime(h["sale_date"]).dt.date
        h["key"] = h["menu_item_name"].astype(str).str.strip().str.lower()
        h = h[h["quantity"] > 0]
        self.by_item_day: Dict[Tuple[date, str], Dict[int, float]] = {}
        for (d, k, hr), q in h.groupby(["sale_date", "key", "hour"])["quantity"].sum().items():
            self.by_item_day.setdefault((d, k), {})[int(hr)] = float(q)
        self.loc_hours: Dict[date, Set[int]] = {}
        for (d, hr) in h.groupby(["sale_date", "hour"]).size().index:
            self.loc_hours.setdefault(d, set()).add(int(hr))
        self.item_curve: Dict[str, Dict[int, float]] = {}
        for (k, hr), q in h.groupby(["key", "hour"])["quantity"].sum().items():
            self.item_curve.setdefault(k, {})[int(hr)] = float(q)

    def has(self, d: date, key: str) -> bool:
        return not self.empty and (d, key) in self.by_item_day

    def _hours_for(self, daypart: str, key: str) -> List[int]:
        if daypart != "all_day":
            return daypart_hours(daypart)
        hrs = set(self.item_curve.get(key, {})) or set(daypart_hours("all_day"))
        return sorted(hrs, key=lambda h: _order(daypart, h))

    def estimate(self, d: date, key: str, daypart: str, sold: float) -> Optional[dict]:
        """Demand estimate from the hours left after the item's last sale. None when not possible."""
        if not self.has(d, key) or sold <= 0:
            return None
        hours = self._hours_for(daypart, key)
        if not hours:
            return None
        pos = {h: i for i, h in enumerate(hours)}
        sold_hours = [h for h in self.by_item_day[(d, key)] if h in pos]
        if not sold_hours:
            return None
        last = max(sold_hours, key=lambda h: pos[h])
        loc_last = max((h for h in self.loc_hours.get(d, set()) if h in pos), key=lambda h: pos[h], default=last)
        curve = self.item_curve.get(key, {})
        w = np.array([curve.get(h, 0.0) for h in hours])
        curve_src = "item_curve"
        if w.sum() < MIN_HOURLY_UNITS_FOR_CURVE:
            w, curve_src = _triangular(len(hours)), "triangular_default"
        frac = float(w[: pos[last] + 1].sum() / w.sum()) if w.sum() > 0 else 0.0
        return {
            "last_sale_hour": last,
            "location_last_hour": loc_last,
            "sold_out_early": pos[loc_last] - pos[last] >= SELLOUT_GAP_HOURS,
            "fraction_elapsed": round(frac, 3),
            "estimate": (sold / frac) if frac >= MIN_FRACTION_ELAPSED else None,
            "curve": curve_src,
        }


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def _zero_streaks(s: pd.Series) -> pd.Series:
    """Length of the run of consecutive zeros each element belongs to (0 for non-zero / missing)."""
    z = (s == 0).to_numpy()
    out = np.zeros(len(z), dtype=int)
    i = 0
    while i < len(z):
        if z[i]:
            j = i
            while j < len(z) and z[j]:
                j += 1
            out[i:j] = j - i
            i = j
        else:
            i += 1
    return pd.Series(out, index=s.index)


def clean_demand(sales: pd.DataFrame, depletion: Optional[Dict[str, Set[date]]] = None,
                 hourly: Optional[pd.DataFrame] = None) -> CleaningResult:
    """
    sales: DataFrame[sale_date, menu_item_name, quantity, (daypart), (revenue), (on_promotion)]
    depletion: lower-cased item name -> dates on which an ingredient in its recipe ran out
    hourly: DataFrame[sale_date, hour, menu_item_name, quantity] (optional)
    """
    df = sales.copy()
    df["sale_date"] = pd.to_datetime(df["sale_date"]).dt.date
    if "daypart" not in df.columns:
        df["daypart"] = "all_day"
    df["daypart"] = df["daypart"].fillna("all_day")
    if "revenue" not in df.columns:
        df["revenue"] = np.nan
    if "on_promotion" not in df.columns:
        df["on_promotion"] = False
    df["on_promotion"] = df["on_promotion"].fillna(False).astype(bool)
    keys = ["sale_date", "daypart", "menu_item_name"]
    grouped = df.groupby(keys, as_index=False)
    agg = grouped.agg(quantity=("quantity", "sum"), on_promotion=("on_promotion", "max"))
    # Revenue stays missing when every row of the group is missing (min_count=1); built-in sum, not a per-group lambda
    agg.insert(4, "revenue", df.groupby(keys)["revenue"].sum(min_count=1).to_numpy())
    agg["raw_quantity"] = agg["quantity"].astype(float)
    agg["was_imputed"] = False
    depletion = {k.strip().lower(): v for k, v in (depletion or {}).items()}
    book = HourlyBook(hourly)

    first_seen = agg.groupby("menu_item_name")["sale_date"].min().to_dict()
    active = agg.groupby(["sale_date", "daypart"])["quantity"].sum()
    active = active[active > 0]
    idx = {(r.sale_date, r.daypart, r.menu_item_name): i for i, r in enumerate(agg.itertuples(index=False))}

    records: List[dict] = []
    new_rows: List[dict] = []
    for dp in sorted(agg["daypart"].unique()):
        dates_dp = sorted(d for (d, p) in active.index if p == dp)
        if len(dates_dp) < 3:
            continue
        sub = agg[agg["daypart"] == dp].pivot_table(index="sale_date", columns="menu_item_name",
                                                     values="quantity", aggfunc="sum").reindex(dates_dp)
        weekdays = pd.Series([d.weekday() for d in dates_dp], index=dates_dp)
        for item in sub.columns:
            s = sub[item].copy()
            s[s.index >= first_seen[item]] = s[s.index >= first_seen[item]].fillna(0.0)
            if not (s > 0).any():
                continue
            expected = pd.Series(np.nan, index=s.index)
            selling = pd.Series(0.0, index=s.index)
            for wd in range(7):
                sw = s[weekdays == wd]
                if sw.empty:
                    continue
                prev = sw.shift(1)
                expected[sw.index] = prev.rolling(4, min_periods=2).median()
                selling[sw.index] = (prev > 0).astype(float).rolling(4, min_periods=1).sum()
            streak = _zero_streaks(s)
            key = item.strip().lower()
            dep_days = depletion.get(key, set())
            s_arr, e_arr = s.to_numpy(dtype=float), expected.to_numpy(dtype=float)
            sel_arr, stk_arr = selling.to_numpy(dtype=float), streak.to_numpy()
            for j in np.flatnonzero(~np.isnan(s_arr) & ~np.isnan(e_arr) & (e_arr > 0)):
                d, q, exp = s.index[j], float(s_arr[j]), float(e_arr[j])
                if q >= SHORTFALL_RATIO * exp:
                    continue     # sold close to normal: every rule below needs a shortfall
                new, reason, detail = None, None, {}
                hr = book.estimate(d, key, dp, q) if book.has(d, key) else None
                if d in dep_days and q < SHORTFALL_RATIO * exp:
                    reason, new = "ingredient_stockout", exp
                    detail = {"signal": "an ingredient in this recipe ran out"}
                    if hr and hr["estimate"] is not None:
                        new = min(max(hr["estimate"], q), HOURLY_CAP * exp)
                        detail.update(hr)
                elif hr and hr["sold_out_early"] and hr["estimate"] is not None and q < SHORTFALL_RATIO * exp:
                    reason, new = "hourly_sellout", min(max(hr["estimate"], q), HOURLY_CAP * exp)
                    detail = {"signal": "stopped selling while the kitchen kept selling other items", **hr}
                elif (q == 0 and d not in dep_days and exp >= MIN_EXPECTED_FOR_ANOMALY
                      and sel_arr[j] >= MIN_RECENT_SELLING_DAYS and 0 < stk_arr[j] <= MAX_ZERO_STREAK):
                    reason, new = "zero_sale_anomaly", exp
                    detail = {"signal": f"sold 0 against a usual {exp:g}; sold on {int(sel_arr[j])} of the last 4 "
                                        f"{d.strftime('%A')}s", "zero_streak_days": int(stk_arr[j])}
                if new is None or new <= q + 1e-9:
                    continue
                new = round(new, 2)
                detail["expected"] = round(exp, 2)
                records.append({"sale_date": d, "daypart": dp, "menu_item_name": item, "sold_qty": q,
                                "imputed_qty": new, "reason": reason, "detail": detail, "was_imputed": True})
                i = idx.get((d, dp, item))
                if i is not None:
                    agg.at[i, "quantity"] = new
                    agg.at[i, "was_imputed"] = True
                else:
                    new_rows.append({"sale_date": d, "daypart": dp, "menu_item_name": item, "quantity": new,
                                     "revenue": np.nan, "on_promotion": False, "raw_quantity": 0.0,
                                     "was_imputed": True})
    if new_rows:
        agg = pd.concat([agg, pd.DataFrame(new_rows)], ignore_index=True)
    records.sort(key=lambda r: (r["sale_date"], r["menu_item_name"], r["daypart"]))
    return CleaningResult(sales=agg, records=records)


# ---------------------------------------------------------------------------
# Ingredient depletion from the stock movement log
# ---------------------------------------------------------------------------

def depletion_dates(movements: List[Tuple[int, date, str, float]]) -> Dict[int, Set[date]]:
    """
    movements: (ingredient_id, movement_date, movement_type, quantity) in the order they were recorded.
    Returns ingredient_id -> dates on which stock was counted at 0 or the running balance reached 0.
    Mirrors app.routers.stock.apply_movement: count sets the level, purchase adds, usage/waste subtract,
    adjustment is signed, and the level never goes below 0. The balance is only trusted after the first count
    or purchase (before that the starting level is unknown).
    """
    out: Dict[int, Set[date]] = {}
    state: Dict[int, Optional[float]] = {}
    for ing, d, mtype, qty in movements:
        bal = state.get(ing)
        qty = float(qty or 0.0)
        if mtype == "count":
            bal = max(0.0, qty)
            if bal <= 1e-9:
                out.setdefault(ing, set()).add(d)
        elif mtype == "purchase":
            bal = (bal or 0.0) + max(qty, 0.0)
        elif bal is not None:
            if mtype in ("usage", "waste"):
                bal = max(0.0, bal - abs(qty))
            elif mtype == "adjustment":
                bal = max(0.0, bal + qty)
            if bal <= 1e-9:
                out.setdefault(ing, set()).add(d)
        state[ing] = bal
    return out


def item_depletion(ingredient_days: Dict[int, Set[date]], recipe_links: List[Tuple[int, str]]) -> Dict[str, Set[date]]:
    """recipe_links: (ingredient_id, dish_name). Returns lower-cased dish name -> depletion dates."""
    out: Dict[str, Set[date]] = {}
    for ing, dish in recipe_links:
        days = ingredient_days.get(ing)
        if days:
            out.setdefault(dish.strip().lower(), set()).update(days)
    return out
