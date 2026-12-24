"""
Sales channels and each item's channel mix.

Forecasts are made for total demand (channel ALL). Dine-in, pickup and 3PD (third-party delivery) views are derived
from history: each item's share of units sold through each channel over the last MIX_DAYS days, using only sales that a
POS tagged with a channel (rows with channel ALL carry no breakdown and are left out).

An item with few tagged sales is pulled toward the store's overall mix, so one odd week does not decide it:
    share_c = (item units in c + PRIOR_UNITS x store share_c) / (item units + PRIOR_UNITS)
With no tagged sales anywhere at the store there is no mix, and the channel views are unavailable.

Packaging (boxes, bags, cups) is used by pickup and 3PD orders only, so a packaging ingredient's requirement is the
item's servings x (pickup share + 3PD share).
"""
from datetime import date, timedelta
from typing import Dict, Iterable, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.db_models import ItemSale

ALL = "ALL"
CHANNELS = ("DINE_IN", "PICKUP", "DELIVERY_3PD")
CHANNEL_LABEL = {"ALL": "All", "DINE_IN": "Dine-in", "PICKUP": "Pickup", "DELIVERY_3PD": "3PD delivery"}
TAKEOUT = ("PICKUP", "DELIVERY_3PD")
MIX_DAYS = 56
PRIOR_UNITS = 10.0          # weight of the store-wide mix when an item has few tagged sales
ITEM_BASIS_UNITS = 20.0     # an item with at least this many tagged units is described as using its own mix
MIN_STORE_UNITS = 20.0      # tagged units a store needs before any mix is trusted


def valid_channel(value: Optional[str]) -> str:
    v = (value or ALL).strip().upper()
    if v != ALL and v not in CHANNELS:
        raise ValueError(f"channel must be one of {[ALL, *CHANNELS]}")
    return v


def _normalise(units: Dict[str, float]) -> Dict[str, float]:
    total = sum(units.get(c, 0.0) for c in CHANNELS)
    return {c: units.get(c, 0.0) / total for c in CHANNELS} if total > 0 else {}


def build_mix(rows: Iterable[tuple]) -> dict:
    """
    rows: (item name, channel, units). Returns
      {"available": bool, "location": {shares, units} | None,
       "items": {item (lower case): {"shares": {...}, "units": n, "basis": "item" | "location", "name": str}}}
    """
    per_item: Dict[str, Dict[str, float]] = {}
    names: Dict[str, str] = {}
    store: Dict[str, float] = {c: 0.0 for c in CHANNELS}
    for name, channel, units in rows:
        if channel not in CHANNELS or not units or units <= 0:
            continue
        k = str(name).strip().lower()
        names.setdefault(k, str(name).strip())
        per_item.setdefault(k, {c: 0.0 for c in CHANNELS})[channel] += float(units)
        store[channel] += float(units)
    store_units = sum(store.values())
    if store_units < MIN_STORE_UNITS:
        return {"available": False, "location": None, "items": {}}
    prior = _normalise(store)
    items = {}
    for k, u in per_item.items():
        n = sum(u.values())
        shares = {c: (u[c] + PRIOR_UNITS * prior[c]) / (n + PRIOR_UNITS) for c in CHANNELS}
        items[k] = {"shares": shares, "units": round(n, 2), "basis": "item" if n >= ITEM_BASIS_UNITS else "location",
                    "name": names[k]}
    return {"available": True, "location": {"shares": prior, "units": round(store_units, 2)}, "items": items}


def location_mix(db: Session, org_id: int, location_id: int, as_of: date) -> dict:
    since = as_of - timedelta(days=MIX_DAYS)
    rows = db.query(ItemSale.menu_item_name, ItemSale.channel, func.sum(ItemSale.quantity)).filter(
        ItemSale.organization_id == org_id, ItemSale.location_id == location_id,
        ItemSale.sale_date > since, ItemSale.sale_date <= as_of, ItemSale.channel.in_(CHANNELS),
    ).group_by(ItemSale.menu_item_name, ItemSale.channel).all()
    return build_mix(rows)


def model_shares(db: Session, org_id: int, location_id: int, start: date, end: date) -> Dict[tuple, Dict[str, float]]:
    """(date, item lower case) -> {channel: share} from the stored channel forecasts (app.ml.channel_forecast)."""
    from app.ml.channel_forecast import shares_from_rows
    from app.models.db_models import ItemForecast
    rows = db.query(ItemForecast.forecast_date, ItemForecast.menu_item_name, ItemForecast.channel,
                    ItemForecast.predicted_qty).filter(
        ItemForecast.organization_id == org_id, ItemForecast.location_id == location_id,
        ItemForecast.channel.in_(CHANNELS), ItemForecast.forecast_date >= start, ItemForecast.forecast_date <= end).all()
    return shares_from_rows(rows, {})


def share_for_day(model: Dict[tuple, Dict[str, float]], mix: dict, day: date, item: str, channel: str):
    """Channel share for one item and day: the channel models when they cover it, else the recent mix.
    Returns (share or None, source 'model' | 'mix')."""
    if channel == ALL:
        return 1.0, "total"
    hit = model.get((day, str(item).strip().lower())) if model else None
    if hit:
        return hit.get(channel, 0.0), "model"
    return share_for(mix, item, channel), "mix"


def item_shares(mix: dict, item: str) -> Optional[Dict[str, float]]:
    """Channel shares for an item: its own (blended) mix, else the store's, else None when there is no mix."""
    if not mix or not mix.get("available"):
        return None
    hit = mix["items"].get(str(item).strip().lower())
    return hit["shares"] if hit else mix["location"]["shares"]


def share_for(mix: dict, item: str, channel: str) -> Optional[float]:
    """Fraction of an item's total demand that comes through `channel` (1.0 for ALL); None when unknown."""
    if channel == ALL:
        return 1.0
    s = item_shares(mix, item)
    return None if s is None else s.get(channel, 0.0)


def takeout_share(mix: dict, item: str) -> Optional[float]:
    s = item_shares(mix, item)
    return None if s is None else sum(s.get(c, 0.0) for c in TAKEOUT)


def public_mix(mix: dict, items: Iterable[str]) -> dict:
    """JSON for the frontend: channel shares for each named item (store mix when it has no tagged sales) + the store mix."""
    if not mix or not mix.get("available"):
        return {"available": False, "location": None, "items": {}}
    out = {}
    for name in items:
        hit = mix["items"].get(str(name).strip().lower())
        shares = hit["shares"] if hit else mix["location"]["shares"]
        out[name] = {**{c: round(shares[c], 4) for c in CHANNELS},
                     "basis": hit["basis"] if hit else "location", "units": hit["units"] if hit else 0}
    loc = mix["location"]
    return {"available": True, "location": {**{c: round(loc["shares"][c], 4) for c in CHANNELS}, "units": loc["units"]},
            "items": out}