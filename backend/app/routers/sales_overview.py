"""
Offline vs online sales across branches, for the Sales overview page.

  GET /sales-overview?days=30&location_ids=2,3&city=Bengaluru&region_id=1

Offline = dine-in + counter pickup / parcel (DINE_IN, PICKUP). Online = delivery apps such as Zomato and Swiggy
(DELIVERY_3PD). Sales imported without an order type (channel ALL) are reported as "untagged", never guessed.

Everything is summed in the database (GROUP BY branch, day, dish and meal period, each by channel), so the response
size depends on the number of branches, days and dishes, not on the number of orders. Only branches the user may
see are included; ids for other branches or organizations are ignored.
"""
from datetime import date, timedelta
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.access import accessible_location_ids
from app.channel_mix import CHANNEL_LABEL
from app.database import get_db
from app.markets import market_info, org_market
from app.middleware import CurrentUser
from app.models.db_models import ItemSale, Location, Region, User

router = APIRouter(prefix="/sales-overview", tags=["sales overview"])

MODES = ("offline", "online", "untagged")
MODE_OF = {"DINE_IN": "offline", "PICKUP": "offline", "DELIVERY_3PD": "online", "ALL": "untagged"}
CHANNEL_NAME = {**CHANNEL_LABEL, "PICKUP": "Pickup / parcel", "DELIVERY_3PD": "Delivery apps", "ALL": "Not tagged"}
MAX_DAYS = 366


def _empty() -> Dict[str, float]:
    return {m: 0.0 for m in MODES}


def _parse_ids(raw: Optional[str]) -> Optional[set]:
    if not raw:
        return None
    try:
        return {int(x) for x in raw.split(",") if x.strip()}
    except ValueError:
        raise HTTPException(status_code=400, detail="location_ids must be a comma-separated list of numbers")


@router.get("")
def sales_overview(
    days: int = 30,
    start: Optional[date] = None,
    end: Optional[date] = None,
    location_ids: Optional[str] = None,
    city: Optional[str] = None,
    region_id: Optional[int] = None,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    org = current_user.organization_id
    end = end or date.today()
    start = start or end - timedelta(days=min(max(days, 1), MAX_DAYS) - 1)
    if start > end:
        raise HTTPException(status_code=400, detail="start must be on or before end")
    if (end - start).days + 1 > MAX_DAYS:
        raise HTTPException(status_code=400, detail=f"Choose at most {MAX_DAYS} days")

    # Branches this user may see (the picker shows all of them; the filters below narrow the report)
    allowed = accessible_location_ids(db, current_user)
    lq = db.query(Location).filter(Location.organization_id == org)
    if allowed is not None:
        lq = lq.filter(Location.id.in_(allowed or {-1}))
    visible = lq.order_by(Location.name).all()
    regions = {r.id: r.name for r in db.query(Region).filter(Region.organization_id == org).all()}

    wanted = _parse_ids(location_ids)
    city_norm = (city or "").strip().lower()
    selected = [l for l in visible
                if (wanted is None or l.id in wanted)
                and (not city_norm or (l.city or "").strip().lower() == city_norm)
                and (region_id is None or l.region_id == region_id)]
    sel_ids = [l.id for l in selected]

    base = db.query(ItemSale).filter(ItemSale.organization_id == org, ItemSale.sale_date >= start,
                                     ItemSale.sale_date <= end, ItemSale.location_id.in_(sel_ids or [-1]))
    qty, rev = func.sum(ItemSale.quantity), func.coalesce(func.sum(ItemSale.revenue), 0.0)

    def grouped(*cols):
        return base.with_entities(*cols, ItemSale.channel, qty, rev).group_by(*cols, ItemSale.channel).all()

    # Branches and channels
    branch_q: Dict[int, Dict[str, float]] = {i: _empty() for i in sel_ids}
    branch_r: Dict[int, Dict[str, float]] = {i: _empty() for i in sel_ids}
    chan: Dict[str, List[float]] = {}
    for loc_id, ch, q, r in grouped(ItemSale.location_id):
        m = MODE_OF.get(ch, "untagged")
        branch_q[loc_id][m] += float(q or 0)
        branch_r[loc_id][m] += float(r or 0)
        c = chan.setdefault(ch if ch in MODE_OF else "ALL", [0.0, 0.0])
        c[0] += float(q or 0)
        c[1] += float(r or 0)

    tot_q, tot_r = _empty(), _empty()
    branches = []
    for l in selected:
        bq, br = branch_q[l.id], branch_r[l.id]
        for m in MODES:
            tot_q[m] += bq[m]
            tot_r[m] += br[m]
        total = sum(bq.values())
        tagged = bq["offline"] + bq["online"]
        branches.append({
            "id": l.id, "name": l.name, "city": l.city, "region": regions.get(l.region_id),
            "qty": {m: round(v, 1) for m, v in bq.items()}, "revenue": {m: round(v, 2) for m, v in br.items()},
            "total_qty": round(total, 1), "total_revenue": round(sum(br.values()), 2),
            "online_share": round(bq["online"] / tagged, 4) if tagged else None,
        })
    branches.sort(key=lambda b: -b["total_qty"])

    # Day by day
    daily_q: Dict[date, Dict[str, float]] = {}
    daily_r: Dict[date, Dict[str, float]] = {}
    for d, ch, q, r in grouped(ItemSale.sale_date):
        m = MODE_OF.get(ch, "untagged")
        daily_q.setdefault(d, _empty())[m] += float(q or 0)
        daily_r.setdefault(d, _empty())[m] += float(r or 0)
    daily = []
    d = start
    while d <= end:                                  # every day in the period, so gaps show as zero
        daily.append({"date": d.isoformat(),
                      "qty": {m: round(v, 1) for m, v in daily_q.get(d, _empty()).items()},
                      "revenue": {m: round(v, 2) for m, v in daily_r.get(d, _empty()).items()}})
        d += timedelta(days=1)

    # Dishes and meal periods
    dish_q: Dict[str, Dict[str, float]] = {}
    dish_r: Dict[str, Dict[str, float]] = {}
    for name, ch, q, r in grouped(ItemSale.menu_item_name):
        m = MODE_OF.get(ch, "untagged")
        dish_q.setdefault(name, _empty())[m] += float(q or 0)
        dish_r.setdefault(name, _empty())[m] += float(r or 0)
    dishes = sorted(({"name": n, "qty": {m: round(v, 1) for m, v in dq.items()},
                      "revenue": {m: round(v, 2) for m, v in dish_r[n].items()},
                      "total_qty": round(sum(dq.values()), 1)} for n, dq in dish_q.items()),
                    key=lambda x: -x["total_qty"])
    part_q: Dict[str, Dict[str, float]] = {}
    for part, ch, q, _ in grouped(ItemSale.daypart):
        part_q.setdefault(part or "all_day", _empty())[MODE_OF.get(ch, "untagged")] += float(q or 0)
    order = {"breakfast": 0, "lunch": 1, "dinner": 2, "late_night": 3, "all_day": 4}
    dayparts = [{"daypart": p, "qty": {m: round(v, 1) for m, v in pq.items()}}
                for p, pq in sorted(part_q.items(), key=lambda kv: order.get(kv[0], 9))]

    total_q = sum(tot_q.values())
    tagged_q = tot_q["offline"] + tot_q["online"]
    market = org_market(db, org)
    return {
        "period": {"start": start.isoformat(), "end": end.isoformat(), "days": (end - start).days + 1},
        "currency": market_info(market)["currency"],
        "filters": {
            "branches": [{"id": l.id, "name": l.name, "city": l.city, "region": regions.get(l.region_id)} for l in visible],
            "cities": sorted({l.city for l in visible if l.city}),
            "regions": [{"id": i, "name": n} for i, n in sorted(regions.items(), key=lambda kv: kv[1])],
        },
        "totals": {
            "qty": round(total_q, 1), "revenue": round(sum(tot_r.values()), 2),
            "by_mode": {m: {"qty": round(tot_q[m], 1), "revenue": round(tot_r[m], 2)} for m in MODES},
            "online_share": round(tot_q["online"] / tagged_q, 4) if tagged_q else None,
            "tagged_share": round(tagged_q / total_q, 4) if total_q else None,
            "branches_selected": len(selected),
            "branches_with_sales": sum(1 for b in branches if b["total_qty"] > 0),
        },
        "by_channel": [{"channel": ch, "label": CHANNEL_NAME.get(ch, ch), "mode": MODE_OF.get(ch, "untagged"),
                        "qty": round(v[0], 1), "revenue": round(v[1], 2)}
                       for ch, v in sorted(chan.items(), key=lambda kv: -kv[1][0])],
        "daily": daily,
        "dayparts": dayparts,
        "branches": branches,
        "dishes": dishes,
    }
