"""
US federal holidays and location-local "today", without external dependencies.

Observed rule: a holiday falling on Saturday is observed Friday, Sunday → Monday.
Restaurants are affected by the actual day (e.g. July 4th) and by the observed
day off for office workers, so both are flagged.
"""
from datetime import date, datetime, timedelta
from functools import lru_cache
from typing import Dict, Optional


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    d = date(year, month, 1)
    offset = (weekday - d.weekday()) % 7
    return d + timedelta(days=offset + 7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    nxt = date(year + (month // 12), month % 12 + 1, 1)
    d = nxt - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


@lru_cache(maxsize=64)
def us_federal_holidays(year: int) -> Dict[date, str]:
    fixed = {
        date(year, 1, 1): "New Year's Day",
        date(year, 6, 19): "Juneteenth",
        date(year, 7, 4): "Independence Day",
        date(year, 11, 11): "Veterans Day",
        date(year, 12, 25): "Christmas Day",
    }
    floating = {
        _nth_weekday(year, 1, 0, 3): "Martin Luther King Jr. Day",
        _nth_weekday(year, 2, 0, 3): "Presidents' Day",
        _last_weekday(year, 5, 0): "Memorial Day",
        _nth_weekday(year, 9, 0, 1): "Labor Day",
        _nth_weekday(year, 10, 0, 2): "Columbus Day",
        _nth_weekday(year, 11, 3, 4): "Thanksgiving Day",
    }
    result = dict(floating)
    for d, name in fixed.items():
        result[d] = name
        if d.weekday() == 5:
            result.setdefault(d - timedelta(days=1), f"{name} (observed)")
        elif d.weekday() == 6:
            result.setdefault(d + timedelta(days=1), f"{name} (observed)")
    return result


def holiday_name(d: date) -> Optional[str]:
    return us_federal_holidays(d.year).get(d)


def is_us_holiday(d: date) -> bool:
    return holiday_name(d) is not None


def local_today(tz_name: Optional[str]) -> date:
    """Today's date in the location's IANA time zone (DST handled by zoneinfo)."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo(tz_name or "America/New_York")).date()
    except Exception:
        return date.today()
