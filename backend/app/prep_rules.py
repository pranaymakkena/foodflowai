"""
Kitchen prep rules. Pure functions, no database.

Batch rounding
  A dish is made in batches of batch_size servings. When any servings are needed, at least min_batch whole batches
  are made:   batches = max(ceil(need / batch_size), ceil(min_batch)),   made = batches x batch_size.
  With the defaults (batch_size 1, min_batch 1) this is plain rounding up to whole servings.

Carry-over
  Leftover prepped food still within its shelf life is used before anything new is made. Staff record leftovers
  ("Left over") when they close a task. Only the most recent completed prep of an item counts, because its leftover
  figure already includes anything older that is still on the shelf. Within that leftover, only the part that came
  from that prep counts (min(leftover, servings made)): guests are assumed to take the oldest stock first (FIFO), so
  whatever is left is the newest, and any older remainder is ignored rather than risk counting spoiled food.
  The food is usable when its prep time + shelf_life_hours is later than SERVICE_START_HOUR on the prep date.

Labor
  minutes = servings made x prep_minutes_per_unit, split across dayparts by the item's recent daypart mix.
"""
import json
import math
from datetime import date, datetime, time, timedelta, timezone
from typing import Dict, Iterable, Optional, Tuple
from zoneinfo import ZoneInfo

SERVICE_START_HOUR = 10      # local hour carry-over must still be good at
EPS = 1e-9


def plan_batches(need: float, batch_size: Optional[float], min_batch: Optional[float]) -> Tuple[int, float]:
    """(whole batches, servings made) for `need` servings."""
    if need is None or need <= EPS:
        return 0, 0.0
    size = batch_size if batch_size and batch_size > 0 else 1.0
    least = math.ceil(min_batch - EPS) if min_batch and min_batch > 0 else 1
    batches = max(math.ceil(need / size - EPS), least)
    return batches, round(batches * size, 3)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)      # naive timestamps were stored as UTC


def usable_carry_over(excess: Optional[float], made: Optional[float], prepared_at: Optional[datetime],
                      shelf_life_hours: Optional[float], prep_date: date, tz_name: Optional[str]
                      ) -> Tuple[float, str]:
    """(servings usable on prep_date, short explanation for the kitchen)."""
    if not excess or excess <= EPS:
        return 0.0, ""
    if prepared_at is None:
        return 0.0, "Leftovers were recorded without a prep time, so they are not counted."
    shelf = shelf_life_hours if shelf_life_hours and shelf_life_hours > 0 else 24.0
    tz = ZoneInfo(tz_name or "America/New_York")
    prepared_local = _aware(prepared_at).astimezone(tz)
    expires = prepared_local + timedelta(hours=shelf)
    opens = datetime.combine(prep_date, time(SERVICE_START_HOUR), tzinfo=tz)
    when = _fmt_time
    fresh = min(excess, made) if made is not None and made > 0 else excess
    if expires <= opens:
        return 0.0, (f"{excess:g} left over from {prepared_local:%a} expired {when(expires)} "
                     f"({shelf:g} h shelf life), so it is not counted.")
    note = f"{fresh:g} left from {prepared_local:%a}, good until {when(expires)}."
    if fresh < excess - EPS:
        note += f" {excess - fresh:g} older leftover not counted."
    return round(fresh, 3), note


def _fmt_time(dt: datetime) -> str:
    """'Wed 3 PM' (no platform-specific strftime flags)."""
    return f"{dt:%a} {int(dt.strftime('%I'))} {dt:%p}"


def split_minutes(minutes: float, daypart_share: Optional[Dict[str, float]]) -> Dict[str, float]:
    """Labor minutes per daypart, in proportion to the item's daypart mix (all_day when there is none)."""
    shares = {k: float(v) for k, v in (daypart_share or {}).items() if v and v > 0}
    total = sum(shares.values())
    if minutes <= EPS:
        return {}
    if total <= EPS:
        return {"all_day": round(minutes, 2)}
    return {k: round(minutes * v / total, 2) for k, v in shares.items()}


def labor_summary(tasks: Iterable) -> dict:
    """Hours by daypart for tasks that are still planned (not skipped, something to make)."""
    by: Dict[str, float] = {}
    total = 0.0
    for t in tasks:
        if getattr(t, "status", None) == "skipped" or not (getattr(t, "planned_qty", 0) or 0) > 0:
            continue
        mins = getattr(t, "prep_minutes", None)
        if not mins or mins <= EPS:
            continue
        total += mins
        parts = None
        raw = getattr(t, "labor_by_daypart", None)
        if raw:
            try:
                parts = json.loads(raw)
            except ValueError:
                parts = None
        for dp, m in (parts or {"all_day": mins}).items():
            by[dp] = by.get(dp, 0.0) + float(m)
    order = ["breakfast", "lunch", "dinner", "late_night", "all_day"]
    return {
        "total_minutes": round(total, 1), "total_hours": round(total / 60.0, 2),
        "by_daypart": [{"daypart": k, "minutes": round(by[k], 1), "hours": round(by[k] / 60.0, 2)}
                       for k in sorted(by, key=lambda x: order.index(x) if x in order else 99)],
    }
