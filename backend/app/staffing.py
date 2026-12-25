"""
Staffing suggestions from the forecast (suggestions only: FoodFlow AI does not publish schedules or run payroll).

Demand per daypart
  units[daypart] = sum over dishes of forecast servings x the dish's daypart share. A dish with no daypart mix
  ("all_day") is spread over the store's open dayparts in proportion to their length in hours.
  Open dayparts = the store's meal periods (default lunch + dinner) plus any daypart the forecast puts sales in.

People needed (cook, server, cashier)
  Staff are planned for the busiest hour of each daypart. Demand inside a daypart follows the same triangular
  shape as the intraday nowcast (busiest in the middle), so peak-hour units = units x peak_fraction(daypart).
  people = max(minimum for the role, ceil(peak-hour units / dishes per staff-hour for the role)).
  Nobody is planned for a daypart with no forecast sales.

Prep
  prep hours[daypart] = prep tasks' labor minutes for that day (or, before the prep list exists,
  forecast servings x prep minutes per serving) split by the dish's daypart mix.
  Cooks do prep in their quiet time first: spare cook hours = cooks x daypart length - units / cook dishes per hour.
  prep people = ceil((prep hours - spare cook hours) / daypart length), 0 when cooks can absorb it all.

Shifts
  One shift = one person for a whole daypart. Shifts are filled day by day in time order. A person can take a shift
  when they have the role (or the skill), are available that weekday and daypart, are not already on an overlapping
  shift that day and stay within their maximum hours that week. People who would not go into overtime come first,
  then people whose main role it is, then the fewest hours so far, then the lowest rate.
  Hours above overtime_after_hours in a week are paid x overtime_multiplier.
  Shifts nobody can take are listed as open shifts and costed at the default labor rate.

Labor %  = labor cost / forecast sales (forecast servings x menu price).
"""
import json
import math
from collections import defaultdict
from datetime import date
from typing import Dict, Iterable, List, Optional

from app.ml.demand_cleaning import DAYPART_WINDOWS

ROLES = ("cook", "server", "cashier", "prep")
SERVICE_ROLES = ("cook", "server", "cashier")
DAYPART_ORDER = ("breakfast", "lunch", "dinner", "late_night")
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
DEFAULT_OPEN = ("lunch", "dinner")
EPS = 1e-9

DEFAULT_SETTINGS = {
    "US": {"dishes_per_staff_hour": {"cook": 20.0, "server": 25.0, "cashier": 40.0},
           "min_staff": {"cook": 1, "server": 1, "cashier": 0, "prep": 0},
           "overtime_after_hours": 40.0, "overtime_multiplier": 1.5},
    "IN": {"dishes_per_staff_hour": {"cook": 20.0, "server": 25.0, "cashier": 40.0},
           "min_staff": {"cook": 1, "server": 1, "cashier": 0, "prep": 0},
           "overtime_after_hours": 48.0, "overtime_multiplier": 2.0},
}


# ---------------------------------------------------------------------------
# Settings (stored per store in locations.staffing_settings)
# ---------------------------------------------------------------------------
def get_settings(raw: Optional[str], market: str) -> dict:
    base = DEFAULT_SETTINGS.get(market, DEFAULT_SETTINGS["US"])
    try:
        saved = json.loads(raw) if raw else {}
    except (TypeError, ValueError):
        saved = {}
    used = []
    out = {}
    for key in ("dishes_per_staff_hour", "min_staff"):
        vals = dict(base[key])
        for role in vals:
            v = (saved.get(key) or {}).get(role)
            if v is None:
                used.append(f"{key}.{role}")
            else:
                vals[role] = float(v) if key == "dishes_per_staff_hour" else int(v)
        out[key] = vals
    for key in ("overtime_after_hours", "overtime_multiplier"):
        if saved.get(key) is None:
            used.append(key)
            out[key] = base[key]
        else:
            out[key] = float(saved[key])
    out["defaults_used"] = sorted(used)
    return out


def clean_settings(data: dict, current: Optional[str]) -> str:
    """Merge validated values into the stored JSON. Raises ValueError with a plain message."""
    try:
        saved = json.loads(current) if current else {}
    except (TypeError, ValueError):
        saved = {}
    for key, roles, lo, hi in (("dishes_per_staff_hour", SERVICE_ROLES, 1, 500), ("min_staff", ROLES, 0, 20)):
        for role, v in (data.get(key) or {}).items():
            if role not in roles:
                raise ValueError(f"Unknown role '{role}' in {key}")
            if v is None:
                (saved.get(key) or {}).pop(role, None)
                continue
            if not lo <= float(v) <= hi:
                raise ValueError(f"{key}.{role} must be between {lo} and {hi}")
            saved.setdefault(key, {})[role] = float(v) if key == "dishes_per_staff_hour" else int(v)
    for key, lo, hi in (("overtime_after_hours", 1, 100), ("overtime_multiplier", 1, 3)):
        if key in data:
            v = data[key]
            if v is None:
                saved.pop(key, None)
            elif not lo <= float(v) <= hi:
                raise ValueError(f"{key} must be between {lo} and {hi}")
            else:
                saved[key] = float(v)
    return json.dumps(saved)


# ---------------------------------------------------------------------------
# Demand shape
# ---------------------------------------------------------------------------
def window_hours(daypart: str) -> float:
    a, b = DAYPART_WINDOWS[daypart]
    return float(b - a)


def peak_fraction(daypart: str) -> float:
    """Share of a daypart's demand in its busiest hour (triangular shape, as in the intraday nowcast)."""
    n = int(window_hours(daypart))
    w = [min(i + 1, n - i) for i in range(n)]
    return max(w) / float(sum(w))


def open_dayparts(meal_periods: Optional[str], shares: Iterable[Dict[str, float]]) -> List[str]:
    opened = {p.strip().lower() for p in (meal_periods or "").split(",") if p.strip().lower() in DAYPART_ORDER}
    if not opened:
        opened = set(DEFAULT_OPEN)
    for s in shares:
        for k, v in (s or {}).items():
            if k in DAYPART_ORDER and v and v > 0:
                opened.add(k)
    return [d for d in DAYPART_ORDER if d in opened]


def spread(amount: float, share: Optional[Dict[str, float]], opened: List[str]) -> Dict[str, float]:
    """Split an amount over dayparts by share; the all_day / unknown part goes to open dayparts by length."""
    out: Dict[str, float] = defaultdict(float)
    if amount <= EPS or not opened:
        return out
    clean = {k: float(v) for k, v in (share or {}).items() if v and v > 0}
    total = sum(clean.values())
    if total <= EPS:
        clean, total = {"all_day": 1.0}, 1.0
    rest = 0.0
    for k, v in clean.items():
        part = amount * v / total
        if k in DAYPART_ORDER:
            out[k] += part
        else:
            rest += part
    if rest > EPS:
        hours = sum(window_hours(d) for d in opened)
        for d in opened:
            out[d] += rest * window_hours(d) / hours
    return out


def people_needed(units: float, daypart: str, per_hour: float, minimum: int) -> int:
    if units <= EPS:
        return 0
    need = math.ceil(units * peak_fraction(daypart) / max(per_hour, EPS) - 1e-6)
    return max(int(minimum), need)


def prep_people(hours: float, daypart: str, minimum: int, spare_cook_hours: float = 0.0) -> int:
    """Cooks do prep in their quiet time first; a prep person covers only what is left."""
    rest = hours - max(0.0, spare_cook_hours)
    if rest <= EPS:
        return int(minimum) if hours > EPS else 0
    return max(int(minimum), math.ceil(rest / window_hours(daypart) - 1e-6))


# ---------------------------------------------------------------------------
# Shift filling
# ---------------------------------------------------------------------------
def is_available(availability: Optional[dict], day: date, daypart: str) -> bool:
    if not availability:
        return True                                   # nothing entered = any time
    slots = availability.get(WEEKDAYS[day.weekday()]) or []
    return "all" in slots or daypart in slots


def _overlaps(a: tuple, b: tuple) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def fill_shifts(slots: List[dict], staff: List[dict], overtime_after: float, overtime_mult: float,
                default_rate: float) -> dict:
    """
    slots: {"date", "daypart", "role", "count"} in time order.
    staff: {"id", "name", "role", "skills", "hourly_rate", "max_hours_week", "availability"}.
    """
    week_hours = defaultdict(float)                   # (staff id, iso year, iso week) -> hours
    busy = defaultdict(list)                          # (staff id, date) -> [(start, end)]
    per_person = {s["id"]: {"staff_id": s["id"], "name": s["name"], "role": s["role"], "hours": 0.0,
                            "overtime_hours": 0.0, "cost": 0.0, "shifts": 0} for s in staff}
    shifts, open_shifts = [], []
    for slot in slots:
        d, dp, role = slot["date"], slot["daypart"], slot["role"]
        start, end = DAYPART_WINDOWS[dp]
        hours = float(end - start)
        wk = d.isocalendar()[:2]
        for _ in range(int(slot["count"])):
            cands = []
            for s in staff:
                if s["role"] != role and role not in (s.get("skills") or []):
                    continue
                if not is_available(s.get("availability"), d, dp):
                    continue
                if any(_overlaps((start, end), b) for b in busy[(s["id"], d)]):
                    continue
                done = week_hours[(s["id"], *wk)]
                if done + hours > (s.get("max_hours_week") or 40.0) + EPS:
                    continue
                ot = max(0.0, done + hours - overtime_after) - max(0.0, done - overtime_after)
                rate = s.get("hourly_rate") or default_rate
                cands.append((ot > EPS, s["role"] != role, done, rate, s["id"], s, ot))
            if not cands:
                open_shifts.append({"date": d, "daypart": dp, "role": role, "hours": hours,
                                    "est_cost": round(hours * default_rate, 2)})
                continue
            cands.sort(key=lambda c: c[:5])
            _, _, done, rate, sid, s, ot = cands[0]
            cost = (hours - ot) * rate + ot * rate * overtime_mult
            week_hours[(sid, *wk)] += hours
            busy[(sid, d)].append((start, end))
            p = per_person[sid]
            p["hours"] += hours
            p["overtime_hours"] += ot
            p["cost"] += cost
            p["shifts"] += 1
            shifts.append({"date": d, "daypart": dp, "role": role, "staff_id": sid, "name": s["name"],
                           "start_hour": start, "end_hour": end, "hours": hours, "overtime_hours": round(ot, 2),
                           "cost": round(cost, 2), "covering": s["role"] != role})
    people = [dict(p, hours=round(p["hours"], 2), overtime_hours=round(p["overtime_hours"], 2),
                   cost=round(p["cost"], 2)) for p in per_person.values()]
    return {"shifts": shifts, "open_shifts": open_shifts, "people": people}
