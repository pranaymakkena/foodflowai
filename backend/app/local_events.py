"""
Local events (concerts, games, festivals, fairs, conferences) and how much they change a store's demand.

Effect of one event on a day
  impact = the manager's own % when set, otherwise
           size lift x distance factor x this store's calibration (below), capped at MAX_AUTO_IMPACT.
  size lift (expected attendance): under 1,000: 3%; 1,000-5,000: 6%; 5,000-20,000: 10%; 20,000+: 15%;
           unknown: 5%.
  distance factor: within 1 km: 1.0; 1-3 km: 0.6; 3-5 km: 0.3; further: 0 (no effect); unknown: 1.0.
  It is applied to the event's part of the day (dinner, lunch, ...) using each dish's daypart mix:
  that daypart's servings x (1 + impact). A dish that doesn't sell in that daypart is unchanged; a dish with no
  daypart history, or an all-day event, gets the whole day lifted. Several events on one day multiply.
  A dish that already has a manager's "local event" override for that day keeps that instead.

Calibration (learned per store)
  After an event, its measured lift = sales that day / average of up to 4 earlier same weekdays without events - 1.
  With 3+ past events that had an automatic estimate, the store's calibration = median(measured / estimated),
  kept between 0.25 and 3. Until then it is 1.

Event sources: entered by hand, or imported from Ticketmaster (TICKETMASTER_API_KEY, free, mostly US/EU) or
PredictHQ (PREDICTHQ_API_TOKEN, paid, includes expected attendance), for the 30 days ahead within 5 km of the store.
"""
import math
from collections import defaultdict
from datetime import date, datetime, timedelta
from statistics import median
from typing import Dict, Iterable, List, Optional, Tuple

import httpx

from app.config import settings

CATEGORIES = ("concert", "sports", "festival", "conference", "community", "other")
DAYPARTS = ("all_day", "breakfast", "lunch", "dinner", "late_night")
MAX_AUTO_IMPACT = 0.5
MIN_CALIBRATION_EVENTS = 3
CALIBRATION_RANGE = (0.25, 3.0)
IMPORT_DAYS = 30
IMPORT_RADIUS_KM = 5
MAX_EVENT_DAYS = 14


def size_lift(attendance: Optional[int]) -> float:
    if attendance is None:
        return 0.05
    if attendance < 1000:
        return 0.03
    if attendance < 5000:
        return 0.06
    if attendance < 20000:
        return 0.10
    return 0.15


def distance_factor(km: Optional[float]) -> float:
    if km is None:
        return 1.0
    if km <= 1:
        return 1.0
    if km <= 3:
        return 0.6
    if km <= 5:
        return 0.3
    return 0.0


def auto_impact(attendance: Optional[int], km: Optional[float], calibration: float = 1.0) -> float:
    return round(min(MAX_AUTO_IMPACT, size_lift(attendance) * distance_factor(km) * calibration), 4)


def event_impact(ev, calibration: float = 1.0) -> Tuple[float, str]:
    """(impact as a fraction, 'manager' | 'estimate')."""
    if ev.impact_pct is not None:
        return float(ev.impact_pct) / 100.0, "manager"
    return auto_impact(ev.expected_attendance, ev.distance_km, calibration), "estimate"


def apply_events_parts(qty: float, daypart_share: Optional[Dict[str, float]],
                       effects: Iterable[Tuple[float, str]]) -> Tuple[float, Dict[str, float]]:
    """
    effects: (impact, daypart). Lifts only the event's daypart when the dish has a daypart mix, and returns the new
    day quantity and the new daypart mix (so staffing and the nowcast see the extra demand at dinner, not all day).
    """
    shares = {k: float(v) for k, v in (daypart_share or {}).items() if v and v > 0}
    total = sum(shares.values())
    parts = {k: float(qty) * v / total for k, v in shares.items()} if total > 0 else {"all_day": float(qty)}
    known_mix = any(k != "all_day" for k in parts)
    for impact, dp in effects:
        if not dp or dp == "all_day" or not known_mix:
            parts = {k: v * max(0.0, 1.0 + impact) for k, v in parts.items()}   # whole day
        elif dp in parts:
            parts[dp] *= max(0.0, 1.0 + impact)
        # else: the dish doesn't sell in that part of the day (e.g. a breakfast dish and an evening match)
    new_qty = sum(parts.values())
    new_share = {k: round(v / new_qty, 4) for k, v in parts.items()} if new_qty > 0 else dict(daypart_share or {})
    return new_qty, new_share


def apply_events(qty: float, daypart_share: Optional[Dict[str, float]], effects: Iterable[Tuple[float, str]]) -> float:
    return apply_events_parts(qty, daypart_share, effects)[0]


def haversine_km(lat1, lon1, lat2, lon2) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


# ---------------------------------------------------------------------------
# Measured lift and calibration
# ---------------------------------------------------------------------------
def measured_lift(day_totals: Dict[date, float], event_day: date, event_days: set) -> Optional[float]:
    """Sales on the event day vs the average of up to 4 earlier same weekdays that had no event."""
    if day_totals.get(event_day, 0) <= 0:
        return None
    base = []
    d = event_day - timedelta(days=7)
    while len(base) < 4 and d >= event_day - timedelta(days=7 * 8):
        if d not in event_days and day_totals.get(d, 0) > 0:
            base.append(day_totals[d])
        d -= timedelta(days=7)
    if len(base) < 2:
        return None
    usual = sum(base) / len(base)
    return round(day_totals[event_day] / usual - 1.0, 4)


def calibration_from(pairs: Iterable[Tuple[Optional[float], float]]) -> Tuple[float, int]:
    """pairs: (measured lift, automatic estimate). Returns (calibration, events used)."""
    ratios = [m / e for m, e in pairs if m is not None and e and e > 0]
    if len(ratios) < MIN_CALIBRATION_EVENTS:
        return 1.0, len(ratios)
    lo, hi = CALIBRATION_RANGE
    return round(min(hi, max(lo, median(ratios))), 3), len(ratios)


# ---------------------------------------------------------------------------
# Providers (HTTP). `transport` lets tests use httpx.MockTransport.
# ---------------------------------------------------------------------------
class EventSourceError(Exception):
    pass


def sources() -> List[dict]:
    return [
        {"provider": "ticketmaster", "name": "Ticketmaster", "configured": bool(settings.TICKETMASTER_API_KEY),
         "detail": "Concerts, sports and shows (mostly US, Canada and Europe). Free key from developer.ticketmaster.com."},
        {"provider": "predicthq", "name": "PredictHQ", "configured": bool(settings.PREDICTHQ_API_TOKEN),
         "detail": "Concerts, sports, festivals, conferences and more, with expected attendance (paid)."},
    ]


TM_CATEGORY = {"music": "concert", "sports": "sports", "arts & theatre": "festival", "film": "other",
               "miscellaneous": "community"}
PHQ_CATEGORY = {"concerts": "concert", "sports": "sports", "festivals": "festival", "conferences": "conference",
                "expos": "conference", "community": "community", "performing-arts": "festival"}


def _day(s: Optional[str]) -> Optional[date]:
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


def fetch_ticketmaster(lat: float, lon: float, start: date, end: date, transport=None) -> List[dict]:
    params = {"apikey": settings.TICKETMASTER_API_KEY, "latlong": f"{lat},{lon}", "radius": IMPORT_RADIUS_KM,
              "unit": "km", "startDateTime": f"{start.isoformat()}T00:00:00Z",
              "endDateTime": f"{end.isoformat()}T23:59:59Z", "size": 100, "sort": "date,asc"}
    with httpx.Client(timeout=20, transport=transport) as c:
        r = c.get("https://app.ticketmaster.com/discovery/v2/events.json", params=params)
    if r.status_code != 200:
        raise EventSourceError(f"Ticketmaster answered {r.status_code}")
    out = []
    for e in (r.json().get("_embedded") or {}).get("events", []):
        d1 = _day(((e.get("dates") or {}).get("start") or {}).get("localDate"))
        if not d1:
            continue
        d2 = _day(((e.get("dates") or {}).get("end") or {}).get("localDate")) or d1
        venue = ((e.get("_embedded") or {}).get("venues") or [{}])[0]
        vloc = venue.get("location") or {}
        km = None
        try:
            km = round(haversine_km(lat, lon, float(vloc["latitude"]), float(vloc["longitude"])), 2)
        except (KeyError, TypeError, ValueError):
            pass
        seg = (((e.get("classifications") or [{}])[0].get("segment") or {}).get("name") or "").lower()
        out.append({"external_id": f"tm:{e.get('id')}", "name": (e.get("name") or "Event")[:200],
                    "category": TM_CATEGORY.get(seg, "other"), "start_date": d1, "end_date": max(d1, d2),
                    "venue": (venue.get("name") or None), "distance_km": km, "expected_attendance": None,
                    "url": e.get("url"), "source": "ticketmaster"})
    return out


def fetch_predicthq(lat: float, lon: float, start: date, end: date, transport=None) -> List[dict]:
    params = {"within": f"{IMPORT_RADIUS_KM}km@{lat},{lon}", "active.gte": start.isoformat(),
              "active.lte": end.isoformat(), "limit": 100, "sort": "start",
              "category": ",".join(PHQ_CATEGORY)}
    headers = {"Authorization": f"Bearer {settings.PREDICTHQ_API_TOKEN}", "Accept": "application/json"}
    with httpx.Client(timeout=20, transport=transport) as c:
        r = c.get("https://api.predicthq.com/v1/events/", params=params, headers=headers)
    if r.status_code != 200:
        raise EventSourceError(f"PredictHQ answered {r.status_code}")
    out = []
    for e in r.json().get("results", []):
        d1 = _day(e.get("start_local") or e.get("start"))
        if not d1:
            continue
        d2 = _day(e.get("end_local") or e.get("end")) or d1
        km = None
        try:
            elon, elat = e["location"][0], e["location"][1]          # PredictHQ gives [longitude, latitude]
            km = round(haversine_km(lat, lon, float(elat), float(elon)), 2)
        except (KeyError, IndexError, TypeError, ValueError):
            pass
        att = e.get("phq_attendance")
        out.append({"external_id": f"phq:{e.get('id')}", "name": (e.get("title") or "Event")[:200],
                    "category": PHQ_CATEGORY.get(e.get("category"), "other"), "start_date": d1,
                    "end_date": max(d1, min(d2, d1 + timedelta(days=MAX_EVENT_DAYS - 1))),
                    "venue": None, "distance_km": km, "expected_attendance": int(att) if att else None,
                    "url": None, "source": "predicthq"})
    return out


FETCHERS = {"ticketmaster": fetch_ticketmaster, "predicthq": fetch_predicthq}


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------
def _models():
    from app.models.db_models import ItemSale, LocalEvent
    return ItemSale, LocalEvent


def store_calibration(db, org_id: int, location_id: int) -> Tuple[float, int]:
    _, LocalEvent = _models()
    past = db.query(LocalEvent).filter(LocalEvent.organization_id == org_id, LocalEvent.location_id == location_id,
                                       LocalEvent.is_active.is_(True), LocalEvent.impact_pct.is_(None),
                                       LocalEvent.measured_lift_pct.isnot(None)).all()
    return calibration_from((e.measured_lift_pct / 100.0, auto_impact(e.expected_attendance, e.distance_km))
                            for e in past)


def update_measured_lifts(db, org_id: int, location_id: int, today: date) -> int:
    """Fill in measured lift for finished events that don't have one yet. Caller commits."""
    from sqlalchemy import func
    ItemSale, LocalEvent = _models()
    todo = db.query(LocalEvent).filter(LocalEvent.organization_id == org_id, LocalEvent.location_id == location_id,
                                       LocalEvent.end_date < today, LocalEvent.measured_lift_pct.is_(None),
                                       LocalEvent.end_date >= today - timedelta(days=400)).all()
    if not todo:
        return 0
    lo = min(e.start_date for e in todo) - timedelta(days=60)
    totals = {d: float(q or 0) for d, q in db.query(ItemSale.sale_date, func.sum(ItemSale.quantity)).filter(
        ItemSale.organization_id == org_id, ItemSale.location_id == location_id,
        ItemSale.sale_date >= lo, ItemSale.sale_date < today).group_by(ItemSale.sale_date).all()}
    all_days = set()
    for e in db.query(LocalEvent).filter(LocalEvent.organization_id == org_id, LocalEvent.location_id == location_id,
                                         LocalEvent.is_active.is_(True), LocalEvent.end_date >= lo).all():
        d = e.start_date
        while d <= e.end_date:
            all_days.add(d)
            d += timedelta(days=1)
    n = 0
    for e in todo:
        lifts = []
        d = e.start_date
        while d <= e.end_date:
            m = measured_lift(totals, d, all_days)
            if m is not None:
                lifts.append(m)
            d += timedelta(days=1)
        if lifts:
            e.measured_lift_pct = round(sum(lifts) / len(lifts) * 100, 1)
            n += 1
    return n


def effects_by_day(db, org_id: int, location_id: int, start: date, end: date) -> Dict[date, List[dict]]:
    """Active events overlapping [start, end], with their impact, per day."""
    _, LocalEvent = _models()
    rows = db.query(LocalEvent).filter(LocalEvent.organization_id == org_id, LocalEvent.location_id == location_id,
                                       LocalEvent.is_active.is_(True), LocalEvent.start_date <= end,
                                       LocalEvent.end_date >= start).all()
    if not rows:
        return {}
    cal, _ = store_calibration(db, org_id, location_id)
    out = defaultdict(list)
    for e in rows:
        impact, how = event_impact(e, cal)
        if abs(impact) < 1e-6:
            continue
        d = max(e.start_date, start)
        while d <= min(e.end_date, end):
            out[d].append({"id": e.id, "name": e.name, "impact": impact, "daypart": e.daypart or "all_day",
                           "how": how})
            d += timedelta(days=1)
    return out


def event_tag(eff: dict) -> str:
    dp = "" if eff["daypart"] in (None, "all_day") else f" ({eff['daypart'].replace('_', ' ')})"
    return f"Event: {eff['name']} {round(eff['impact'] * 100):+d}%{dp}"
