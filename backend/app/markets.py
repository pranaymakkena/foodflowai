"""
Markets: US (default) and India (IN).

An organization's market comes from `Organization.country` ("IN" → India, anything else → US), chosen once at
signup. Everything market-specific lives here so US behaviour is untouched:

  * currency and display locale,
  * plan prices (INR amounts are set by FoodFlow AI, not converted from USD),
  * public holidays and festivals used by the forecast,
  * how money is written in emails.

Money columns keep their existing names (e.g. `*_usd`, `*_cents`). For an Indian organization they hold rupees
and paise, entered and shown as such. Nothing is converted between currencies.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

DEFAULT_MARKET = "US"

MARKETS = {
    "US": {"code": "US", "country": "US", "currency": "USD", "symbol": "$", "locale": "en-US",
           "timezone": "America/New_York", "weight_unit": "lb", "holiday_label": "US holiday"},
    "IN": {"code": "IN", "country": "IN", "currency": "INR", "symbol": "₹", "locale": "en-IN",
           "timezone": "Asia/Kolkata", "weight_unit": "kg", "holiday_label": "Indian holiday or festival"},
}

# Plan prices per location, in minor units (cents / paise). Annual = 10 x monthly (2 months free) in both markets.
PLAN_PRICES = {
    "US": {"starter": (4900, 49000), "growth": (9900, 99000)},
    "IN": {"starter": (99900, 999000), "growth": (199900, 1999000)},
}
KG_PER_LB = 0.45359237


# Rough food-cost rates used ONLY by the older estimate screens (classic Dashboard, Analytics) when real prices
# aren't known. Every screen that uses them labels the figure as an estimate. US rates are $/lb (unchanged);
# Indian rates are typical ₹/kg and converted to ₹/lb because quantities are stored in pounds.
_ESTIMATE_RATES = {
    "US": {"waste": 3.00, "blended": 3.50, "main": 3.50, "side": 1.50, "starch": 1.00},          # per lb
    "IN": {"waste": 150.0, "blended": 180.0, "main": 250.0, "side": 80.0, "starch": 60.0},       # per kg
}


def estimate_rate_per_lb(market: str, kind: str) -> float:
    if market == "IN":
        return _ESTIMATE_RATES["IN"][kind] * KG_PER_LB
    return _ESTIMATE_RATES["US"][kind]


def format_weight_from_lbs(lbs: float, market: str, digits: int = 1) -> str:
    return f"{lbs * KG_PER_LB:.{digits}f} kg" if market == "IN" else f"{lbs:.{digits}f} lbs"


def market_code(country: Optional[str]) -> str:
    return "IN" if (country or "").strip().upper() in ("IN", "IND", "INDIA") else DEFAULT_MARKET


def market_info(code: Optional[str]) -> dict:
    return MARKETS.get(code or DEFAULT_MARKET, MARKETS[DEFAULT_MARKET])


def org_market(db: Session, org_id: int) -> str:
    from app.models.db_models import Organization
    org = db.query(Organization.country).filter(Organization.id == org_id).first()
    return market_code(org[0] if org else None)


def plan_price_minor(market: str, plan_code: str, interval: str) -> Optional[int]:
    """Price per location in cents/paise, or None for custom-priced plans."""
    prices = PLAN_PRICES.get(market, PLAN_PRICES[DEFAULT_MARKET]).get(plan_code)
    if prices is None:
        return None
    return prices[0] if interval == "month" else prices[1]


# ---------------------------------------------------------------------------
# Money formatting (for emails and notes written by the server)
# ---------------------------------------------------------------------------

def _indian_group(whole: str) -> str:
    if len(whole) <= 3:
        return whole
    head, tail = whole[:-3], whole[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts + [tail])


def format_money(amount_major: float, currency: str, decimals: int = 2) -> str:
    """12345.5 -> '$12,345.50' (USD) or '₹12,345.50' (INR, lakh/crore grouping)."""
    sign = "-" if amount_major < 0 else ""
    text = f"{abs(amount_major):.{decimals}f}"
    whole, _, frac = text.partition(".")
    if currency == "INR":
        body = f"₹{_indian_group(whole)}"
    else:
        body = f"${int(whole):,}"
    return f"{sign}{body}" + (f".{frac}" if frac else "")


# ---------------------------------------------------------------------------
# Holidays (used by the forecast through a context variable, so no signature changes ripple through the model code)
# ---------------------------------------------------------------------------

_current_market: ContextVar[str] = ContextVar("foodflow_market", default=DEFAULT_MARKET)


@contextmanager
def use_market(market: str):
    token = _current_market.set(market if market in MARKETS else DEFAULT_MARKET)
    try:
        yield
    finally:
        _current_market.reset(token)


def current_market() -> str:
    return _current_market.get()


def holiday_flags(d: date, market: Optional[str] = None) -> dict:
    """
    US or India holiday lookup for one date.
    is_holiday: the date is a public holiday or festival. is_holiday_eve: the next day is one and today is not
    (so Christmas Eve, or the day before Diwali; a long weekend's first day counts once).
    """
    name = holiday_name(d, market)
    nxt = holiday_name(d + timedelta(days=1), market)
    return {
        "is_holiday": name is not None,
        "is_holiday_eve": name is None and nxt is not None,
        "holiday_name": name,
        "next_holiday_name": nxt if name is None else None,
    }


def holiday_name(d: date, market: Optional[str] = None, region: Optional[str] = None) -> Optional[str]:
    """National holiday or festival name, plus the store's state festivals in India (Ugadi in Karnataka, Onam in
    Kerala, ...). region: state code; defaults to the store set with use_region()."""
    market = market or _current_market.get()
    if market == "IN":
        from app.in_holidays_data import INDIA_HOLIDAYS
        national = INDIA_HOLIDAYS.get(d.year, {}).get(d.isoformat())
        code = region if region is not None else _current_region.get()
        if code:
            from app.in_regional_holidays_data import REGIONAL_HOLIDAYS
            regional = REGIONAL_HOLIDAYS.get(code, {}).get(d.year, {}).get(d.isoformat())
            if regional:
                return regional          # the state's name already includes a national day on the same date
        return national
    from app.us_calendar import holiday_name as us_holiday_name
    return us_holiday_name(d)


IST = timezone(timedelta(hours=5, minutes=30), "IST")


def fmt_day(value) -> str:
    """A date for people to read: DD-MM-YYYY. Accepts a date, a datetime or an ISO string; '' for nothing.
    (The API and database keep ISO YYYY-MM-DD, which sorts and parses safely.)"""
    if value is None or value == "":
        return ""
    if isinstance(value, str):
        try:
            value = date.fromisoformat(value[:10])
        except ValueError:
            return value
    return value.strftime("%d-%m-%Y")


def fmt_ts_ist(value) -> str:
    """A timestamp for people to read, in India time (UTC+5:30): 'DD-MM-YYYY HH:MM IST'. Naive values are UTC,
    as the server stores them."""
    if value is None:
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(IST).strftime("%d-%m-%Y %H:%M IST")


# The store's Indian state code while one store is being forecast or shown (see use_region)
_current_region: ContextVar[Optional[str]] = ContextVar("foodflow_region", default=None)


def state_code(state: Optional[str]) -> Optional[str]:
    """'Karnataka', 'karnataka', 'KA', 'Telangana' or 'TG' -> the state code used by the regional calendar."""
    if not state or not str(state).strip():
        return None
    from app.in_regional_holidays_data import STATE_CODES
    return STATE_CODES.get(str(state).strip().lower())


@contextmanager
def use_region(state: Optional[str]):
    """Use this store's state festivals in holiday lookups inside the block (India only)."""
    token = _current_region.set(state_code(state))
    try:
        yield
    finally:
        _current_region.reset(token)
