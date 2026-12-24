"""
Channel-specific forecasting with reconciliation.

When a store has enough sales tagged by order type, dine-in, pickup and delivery apps are each forecast on their
own history (the same engine as the total, so each channel gets its own weekday pattern, weather and holiday
effects: rain can lower dine-in and raise delivery). The total forecast still drives prep and buying, so the
channel forecasts are reconciled to it, top-down by their own proportions:

    channel_c' = total x channel_c / (sum of channel forecasts)       for each item and day

so the three channels always add up to the total. An item or day the channel models don't cover falls back to the
item's recent channel mix (app.channel_mix), and the response says which source was used.

Readiness (per store): at least MIN_TAGGED_DAYS days with tagged sales in the last 8 weeks, and at least
MIN_TAGGED_SHARE of units in that window tagged. Per item: at least MIN_ITEM_TAGGED_DAYS days with tagged sales.
"""
from datetime import date, timedelta
from typing import Dict, Iterable, List, Optional, Tuple

import pandas as pd

CHANNELS = ("DINE_IN", "PICKUP", "DELIVERY_3PD")
WINDOW_DAYS = 56
MIN_TAGGED_DAYS = 42
MIN_TAGGED_SHARE = 0.6
MIN_ITEM_TAGGED_DAYS = 28


def readiness(sales: pd.DataFrame, as_of: date) -> dict:
    """sales: [sale_date, menu_item_name, quantity, channel]."""
    if sales is None or sales.empty or "channel" not in sales.columns:
        return {"ready": False, "tagged_days": 0, "tagged_share": 0.0,
                "reason": "No sales with an order type yet."}
    d = sales.copy()
    d["sale_date"] = pd.to_datetime(d["sale_date"]).dt.date
    d = d[(d["sale_date"] > as_of - timedelta(days=WINDOW_DAYS)) & (d["sale_date"] <= as_of)]
    if d.empty:
        return {"ready": False, "tagged_days": 0, "tagged_share": 0.0, "reason": "No sales in the last 8 weeks."}
    tagged = d[d["channel"].isin(CHANNELS)]
    days = int(tagged["sale_date"].nunique())
    share = float(tagged["quantity"].sum() / d["quantity"].sum()) if d["quantity"].sum() > 0 else 0.0
    ready = days >= MIN_TAGGED_DAYS and share >= MIN_TAGGED_SHARE
    if ready:
        reason = f"{days} days of sales by order type in the last 8 weeks ({share:.0%} of units)."
    elif days < MIN_TAGGED_DAYS:
        reason = (f"Only {days} days with sales by order type in the last 8 weeks ({MIN_TAGGED_DAYS} needed); "
                  "using each dish's recent channel mix instead.")
    else:
        reason = (f"Only {share:.0%} of recent units have an order type ({MIN_TAGGED_SHARE:.0%} needed); "
                  "using each dish's recent channel mix instead.")
    return {"ready": ready, "tagged_days": days, "tagged_share": round(share, 3), "reason": reason}


def channel_frames(sales: pd.DataFrame, as_of: date) -> Dict[str, pd.DataFrame]:
    """Per channel: the tagged sales of items with enough tagged history (columns as the engine expects)."""
    d = sales[sales["channel"].isin(CHANNELS)].copy()
    d["sale_date"] = pd.to_datetime(d["sale_date"]).dt.date
    recent = d[d["sale_date"] > as_of - timedelta(days=WINDOW_DAYS)]
    days_per_item = recent.groupby(recent["menu_item_name"].str.strip().str.lower())["sale_date"].nunique()
    keep = set(days_per_item[days_per_item >= MIN_ITEM_TAGGED_DAYS].index)
    d = d[d["menu_item_name"].str.strip().str.lower().isin(keep)]
    cols = [c for c in ("sale_date", "menu_item_name", "daypart", "quantity", "revenue", "on_promotion") if c in d.columns]
    return {c: d[d["channel"] == c][cols].reset_index(drop=True) for c in CHANNELS}


def reconcile(total: Dict[Tuple[date, str], float],
              channels: Dict[str, Dict[Tuple[date, str], float]]) -> Dict[Tuple[date, str], Dict[str, float]]:
    """(date, item) -> {channel: reconciled qty}, only where the channel forecasts sum to more than zero."""
    out = {}
    for key, t in total.items():
        raw = {c: max(float(channels.get(c, {}).get(key, 0.0)), 0.0) for c in CHANNELS}
        s = sum(raw.values())
        if s <= 0:
            continue
        out[key] = {c: round(t * raw[c] / s, 2) for c in CHANNELS}
    return out


def shares_from_rows(rows: Iterable[Tuple[date, str, str, float]],
                     totals: Dict[Tuple[date, str], float]) -> Dict[Tuple[date, str], Dict[str, float]]:
    """Stored channel rows (date, item, channel, qty) -> share of the stored total, per (date, item lower case)."""
    acc: Dict[Tuple[date, str], Dict[str, float]] = {}
    for d, item, ch, q in rows:
        acc.setdefault((d, item.strip().lower()), {})[ch] = float(q or 0)
    out = {}
    for key, per in acc.items():
        s = sum(per.values())
        if s > 0:
            out[key] = {c: per.get(c, 0.0) / s for c in CHANNELS}
    return out
