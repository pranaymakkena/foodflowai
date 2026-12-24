"""
Cold-start analogs: forecast a new store or a new menu item from a comparable one.

  Store analog   Location.analog_location_id + analog_scale_factor. While the store has under 21 days of sales, each
                 item that also sells at the analog store is forecast as the analog store's forecast x scale.
  Item analog    MenuItem.analog_menu_item_id + analog_item_scale_factor. While the item has under 21 days of sales
                 (or none), it is forecast as the analog item's forecast x scale. The analog item can be at this
                 store or another one. An item analog takes priority over the store analog for that item.

Once an item (or the whole store) has MIN_DAYS_FOR_MODEL (21) days of its own sales, its own model takes over
automatically. similar_stores() ranks candidate analog stores by menu overlap, place and size.
The analog's numbers are the model forecast before manager overrides; overrides on the new item still apply on top.
Source forecasts come from the latest stored run when it covers every target day, otherwise they are computed fresh.
"""
import json
import math
from datetime import date, timedelta
from typing import Callable, Dict, List, Optional

from sqlalchemy.orm import Session

from app.ml.item_forecast import MIN_DAYS_FOR_MODEL, ForecastOutput, ItemResult
from app.models.db_models import ItemForecast, Location, Menu, MenuItem


def _key(name: str) -> str:
    return str(name).strip().lower()


class _Source:
    """One source location's forecast, keyed by lower-cased item name."""

    def __init__(self, location: Location, items: Dict[str, dict], fresh: bool):
        self.location, self.items, self.fresh = location, items, fresh


def _from_stored(db: Session, org_id: int, location_id: int, targets: List[date]) -> Optional[Dict[str, dict]]:
    rows = db.query(ItemForecast).filter(
        ItemForecast.organization_id == org_id, ItemForecast.location_id == location_id, ItemForecast.channel == "ALL",
        ItemForecast.forecast_date >= targets[0], ItemForecast.forecast_date <= targets[-1]).all()
    items: Dict[str, dict] = {}
    for r in rows:
        try:
            ex = json.loads(r.explanation) if r.explanation else {}
        except ValueError:
            ex = {}
        it = items.setdefault(_key(r.menu_item_name), {"name": r.menu_item_name, "by_date": {},
                                                       "daypart_share": ex.get("daypart_share") or {"all_day": 1.0},
                                                       "tier": ex.get("velocity_tier"), "history_days": None})
        it["by_date"][r.forecast_date] = (r.predicted_qty, r.lower_qty, r.upper_qty)
    if not items or not any(all(t in v["by_date"] for t in targets) for v in items.values()):
        return None
    return {k: v for k, v in items.items() if all(t in v["by_date"] for t in targets)}


def _from_output(out: ForecastOutput) -> Dict[str, dict]:
    return {_key(it.item): {"name": it.item, "by_date": {d: (p, lo, hi) for d, p, lo, hi in
                                                         zip(it.dates, it.predicted, it.lower, it.upper)},
                            "daypart_share": it.daypart_share, "tier": it.velocity_tier,
                            "history_days": it.history_days}
            for it in out.items}


def _scaled(src: dict, targets: List[date], scale: float):
    pred, lo, hi = [], [], []
    for t in targets:
        p, l, h = src["by_date"][t]
        pred.append(round(p * scale, 2))
        lo.append(None if l is None else round(l * scale, 2))
        hi.append(None if h is None else round(h * scale, 2))
    return pred, lo, hi


def _analog_item(item: str, targets: List[date], src: dict, src_loc: Location, scale: float, own_days: int,
                 kind: str, day_infos: Dict[date, dict], same_store: bool) -> ItemResult:
    pred, lo, hi = _scaled(src, targets, scale)
    who = src["name"] if same_store else f"{src['name']} at {src_loc.name}"
    info = {"source_item": src["name"], "source_location": src_loc.name, "source_location_id": src_loc.id,
            "scale": scale, "kind": kind, "own_history_days": own_days}
    expl = []
    for t, p, l, h in zip(targets, pred, lo, hi):
        di = day_infos.get(t, {})
        prep = int(math.ceil(p))
        expl.append({
            "comparison": {"same_day_last_week": None, "same_weekday_4w_avg": None, "avg_28_day": None},
            "drivers": [f"Estimated from {who} x {scale:g}: {item} has {own_days} day(s) of its own sales "
                        f"({MIN_DAYS_FOR_MODEL} needed for its own forecast)."] + (
                           [f"{day_infos[t]['tags'][0]}."] if di.get("tags") else []),
            "model_tags": [f"Analog: {scale:g}x {src['name']}"],
            "day_tags": di.get("tags", []),
            "confidence": ("Range scaled from the analog's own forecast range." if l is not None
                           else "No range shown: this is an estimate from a comparable item."),
            "data_sufficiency": "insufficient", "history_days": own_days, "method": "analog",
            "action": f"Prep {prep}. Estimated from {who}; check the first services and adjust the scale if it runs high or low.",
            "velocity_tier": None, "tier_label": None, "quantile_alpha": None, "median_qty": None,
            "substitution_group": None, "imputed_days": 0, "analog": info,
        })
    return ItemResult(item=item, dates=list(targets), predicted=pred, lower=lo, upper=hi, sufficiency="insufficient",
                      history_days=own_days, explanations=expl, daypart_share=src["daypart_share"],
                      velocity_tier=None, quantile_alpha=None, analog=info)


def apply_analogs(db: Session, org_id: int, loc: Location, out: Optional[ForecastOutput], start: date,
                  horizon_days: int, compute: Callable[[int], Optional[ForecastOutput]],
                  day_infos: Optional[Dict[date, dict]] = None) -> Optional[ForecastOutput]:
    """
    Replace or add forecasts for items that fall under the 28-day rule. Returns the (possibly new) output, or `out`
    unchanged when no analog applies. `compute(location_id)` runs a fresh forecast for another store.
    """
    menu_items = db.query(MenuItem, Menu.location_id).join(Menu, Menu.id == MenuItem.menu_id).filter(
        Menu.organization_id == org_id, Menu.location_id == loc.id).all()
    own_menu = {_key(mi.dish_name): mi for mi, _ in menu_items}
    own_days = out.history_days if out is not None else 0
    loc_analog = bool(loc.analog_location_id) and own_days < MIN_DAYS_FOR_MODEL
    item_analogs = {k: mi for k, mi in own_menu.items() if mi.analog_menu_item_id}
    if not loc_analog and not item_analogs:
        return out

    targets = out.items[0].dates if (out is not None and out.items) else [start + timedelta(days=i) for i in range(horizon_days)]
    own = {_key(it.item): it for it in (out.items if out is not None else [])}
    day_infos = day_infos or {}
    sources: Dict[int, Optional[_Source]] = {}

    def source(location_id: int) -> Optional[_Source]:
        if location_id not in sources:
            sl = db.query(Location).filter(Location.id == location_id, Location.organization_id == org_id).first()
            items, fresh = None, False
            if sl is not None:
                if sl.id == loc.id:
                    items = _from_output(out) if out is not None else None
                else:
                    items = _from_stored(db, org_id, sl.id, targets)
                    if items is None:
                        fo = compute(sl.id)
                        if fo is not None and fo.items:
                            items, fresh = _from_output(fo), True
            sources[location_id] = _Source(sl, items, fresh) if (sl is not None and items) else None
        return sources[location_id]

    new_items: Dict[str, ItemResult] = {}

    def usable(src_key: str, src_loc_id: int):
        s = source(src_loc_id)
        if s is None or src_key not in s.items:
            return None
        e = s.items[src_key]
        if not all(t in e["by_date"] for t in targets):
            return None
        return s, e

    candidates = set(own) | set(own_menu)
    store_src = source(loc.analog_location_id) if loc_analog else None
    if loc_analog and not candidates and store_src is not None:
        candidates = set(store_src.items)           # empty new store: take the analog's whole menu
    scale_loc = float(loc.analog_scale_factor or 1.0)
    for key in sorted(candidates):
        existing = own.get(key)
        item_days = existing.history_days if existing is not None else 0
        if item_days >= MIN_DAYS_FOR_MODEL:
            continue
        name = existing.item if existing else (own_menu[key].dish_name if key in own_menu
                                              else store_src.items[key]["name"])
        mi = item_analogs.get(key)
        found = None
        if mi is not None:
            row = db.query(MenuItem.dish_name, Menu.location_id).join(Menu, Menu.id == MenuItem.menu_id).filter(
                MenuItem.id == mi.analog_menu_item_id, Menu.organization_id == org_id).first()
            if row is not None and not (row[1] == loc.id and _key(row[0]) == key):
                got = usable(_key(row[0]), row[1])
                if got is not None:
                    found = (got, float(mi.analog_item_scale_factor or 1.0), "item")
        if found is None and loc_analog and store_src is not None:
            got = usable(key, loc.analog_location_id)
            if got is not None:
                found = (got, scale_loc, "store")
        if found is None:
            continue
        (s, e), scale, kind = found
        new_items[key] = _analog_item(name, targets, e, s.location, scale, item_days, kind, day_infos,
                                      same_store=(s.location.id == loc.id))

    if not new_items:
        return out
    if out is None:
        out = ForecastOutput(method="analog", reason="", history_days=0, horizon_days=len(targets), horizon_note=None,
                             metrics={}, days=[day_infos[t] for t in targets if t in day_infos])
    kept = [it for it in out.items if _key(it.item) not in new_items]
    out.items = kept + [new_items[k] for k in sorted(new_items)]
    out.skipped_items = [n for n in out.skipped_items if _key(n) not in new_items]
    by_kind = {"store": sum(1 for v in new_items.values() if v.analog["kind"] == "store"),
               "item": sum(1 for v in new_items.values() if v.analog["kind"] == "item")}
    out.metrics = {**out.metrics, "analog": {"items": len(new_items), **by_kind,
                                             "store_analog": loc.analog_location_id if loc_analog else None}}
    if by_kind["store"] and (out.method in ("cold_start", "none", "analog") or not out.items):
        sname = store_src.location.name if store_src else "the analog store"
        out.method = "analog"
        out.reason = (f"{loc.name} has {own_days} day(s) of sales ({MIN_DAYS_FOR_MODEL} needed for its own model). "
                      f"{by_kind['store']} item(s) use {sname}'s forecast x {scale_loc:g}"
                      + (f"; {by_kind['item']} use an analog item." if by_kind["item"] else "."))
    elif by_kind["item"]:
        out.reason = (out.reason + " " if out.reason else "") + f"{by_kind['item']} new item(s) use an analog item's forecast."
    return out


# ---------------------------------------------------------------------------
# Similar stores (suggested analogs)
# ---------------------------------------------------------------------------

def similar_stores(db: Session, org_id: int, location_id: int, limit: int = 5) -> List[dict]:
    """
    Rank the organization's other stores as analogs for this one. Score out of 100:
      60 x menu overlap (Jaccard of dish names), +20 same city, +10 same state, +10 similar size
      (avg_daily_meals within 30%). Only stores with MIN_DAYS_FOR_MODEL days of their own sales qualify, since the
      analog lends its forecast. Suggested scale = this store's expected daily meals / the analog's, else 1.
    """
    from sqlalchemy import func as sfunc
    from app.models.db_models import ItemSale
    me = db.query(Location).filter(Location.id == location_id, Location.organization_id == org_id).first()
    if me is None:
        return []

    def menu_of(loc_id):
        return {_key(n) for (n,) in db.query(MenuItem.dish_name).join(Menu, Menu.id == MenuItem.menu_id)
                .filter(Menu.organization_id == org_id, Menu.location_id == loc_id).all()}

    mine = menu_of(me.id)
    days = dict(db.query(ItemSale.location_id, sfunc.count(sfunc.distinct(ItemSale.sale_date))).filter(
        ItemSale.organization_id == org_id).group_by(ItemSale.location_id).all())
    out = []
    for o in db.query(Location).filter(Location.organization_id == org_id, Location.id != me.id).all():
        if days.get(o.id, 0) < MIN_DAYS_FOR_MODEL:
            continue
        theirs = menu_of(o.id)
        overlap = len(mine & theirs) / len(mine | theirs) if (mine or theirs) else 0.0
        reasons = [f"{overlap:.0%} of dishes in common"]
        score = 60 * overlap
        if me.city and o.city and me.city.strip().lower() == o.city.strip().lower():
            score += 20
            reasons.append("same city")
        elif me.state and o.state and me.state.strip().lower() == o.state.strip().lower():
            score += 10
            reasons.append("same state")
        scale = 1.0
        if me.avg_daily_meals and o.avg_daily_meals:
            scale = round(max(min(me.avg_daily_meals / o.avg_daily_meals, 20), 0.05), 2)
            if abs(scale - 1) <= 0.3:
                score += 10
                reasons.append("similar size")
        out.append({"location_id": o.id, "name": o.name, "score": round(score), "menu_overlap": round(overlap, 3),
                    "suggested_scale": scale, "history_days": days.get(o.id, 0), "reasons": reasons})
    out.sort(key=lambda r: (-r["score"], -r["history_days"]))
    return out[:limit]