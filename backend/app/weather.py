"""
Weather for the forecast model, cached per store and day in location_weather_daily.

  History   NASA POWER daily point API (free, no key, global). Used to train the model.
            https://power.larc.nasa.gov/api/temporal/daily/point
  Forecast  OpenWeather 5-day / 3-hour forecast, only when OPENWEATHER_API_KEY is set. At most one call per store per
            day; later calls the same day reuse the stored rows. https://openweathermap.org/forecast5
  Fallback  Any failure (no coordinates, offline, bad key, timeout) is logged and skipped. The forecast then runs on
            whatever is cached plus seasonal norms; nothing here raises into the forecast request.
"""
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models.db_models import Location, LocationWeatherDaily

logger = logging.getLogger("uvicorn.error")

NASA_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
OWM_URL = "https://api.openweathermap.org/data/2.5/forecast"
ZIP_URL = "https://api.zippopotam.us"
NASA_FILL = -999.0
NASA_LATENCY_DAYS = 7          # days newer than this may not be published yet
MIN_HISTORY_DAYS = 365         # fetch at least a year back so seasonal norms exist
TIMEOUT = 12.0
MIN_SLOTS_PER_DAY = 6          # of 8 three-hour slots; a partial day would understate the high


def c_to_f(c: float) -> float:
    return c * 9.0 / 5.0 + 32.0


def _client(transport: Optional[httpx.BaseTransport] = None) -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT, transport=transport)


def fetch_nasa_history(lat: float, lon: float, start: date, end: date,
                       transport: Optional[httpx.BaseTransport] = None) -> Dict[date, dict]:
    """Daily high/low (deg F) and precipitation (mm) for [start, end]; days NASA has not published are omitted."""
    params = {"parameters": "T2M_MAX,T2M_MIN,PRECTOTCORR", "community": "RE", "latitude": f"{lat:.4f}",
              "longitude": f"{lon:.4f}", "start": start.strftime("%Y%m%d"), "end": end.strftime("%Y%m%d"),
              "format": "JSON"}
    with _client(transport) as c:
        r = c.get(NASA_URL, params=params)
        r.raise_for_status()
        p = r.json()["properties"]["parameter"]
    out: Dict[date, dict] = {}
    for key, tmax in p.get("T2M_MAX", {}).items():
        if tmax is None or float(tmax) <= NASA_FILL + 1:
            continue
        tmin, mm = p.get("T2M_MIN", {}).get(key), p.get("PRECTOTCORR", {}).get(key)
        out[datetime.strptime(key, "%Y%m%d").date()] = {
            "temp_max_f": round(c_to_f(float(tmax)), 1),
            "temp_min_f": round(c_to_f(float(tmin)), 1) if tmin is not None and float(tmin) > NASA_FILL + 1 else None,
            "precip_mm": round(float(mm), 2) if mm is not None and float(mm) > NASA_FILL + 1 else None,
            "precip_prob": None, "weather_code": None, "source": "nasa_power",
        }
    return out


def fetch_openweather_forecast(lat: float, lon: float, api_key: str,
                               transport: Optional[httpx.BaseTransport] = None) -> Dict[date, dict]:
    """Per local day: high, low, highest chance of rain, rain + snow mm, condition id. Only days with enough slots."""
    with _client(transport) as c:
        r = c.get(OWM_URL, params={"lat": f"{lat:.4f}", "lon": f"{lon:.4f}", "appid": api_key, "units": "metric"})
        r.raise_for_status()
        body = r.json()
    offset = int((body.get("city") or {}).get("timezone") or 0)
    days: Dict[date, List[dict]] = {}
    for slot in body.get("list", []):
        local = datetime.fromtimestamp(int(slot["dt"]) + offset, tz=timezone.utc).date()
        days.setdefault(local, []).append(slot)
    out: Dict[date, dict] = {}
    for d, slots in days.items():
        if len(slots) < MIN_SLOTS_PER_DAY:
            continue
        pops = [(float(s.get("pop") or 0.0), s) for s in slots]
        wettest = max(pops, key=lambda x: x[0])[1]
        mm = sum(float((s.get("rain") or {}).get("3h", 0.0)) + float((s.get("snow") or {}).get("3h", 0.0)) for s in slots)
        out[d] = {
            "temp_max_f": round(c_to_f(max(float(s["main"].get("temp_max", s["main"]["temp"])) for s in slots)), 1),
            "temp_min_f": round(c_to_f(min(float(s["main"].get("temp_min", s["main"]["temp"])) for s in slots)), 1),
            "precip_prob": round(max(p for p, _ in pops), 2),
            "precip_mm": round(mm, 2),
            "weather_code": int((wettest.get("weather") or [{}])[0].get("id") or 0) or None,
            "source": "openweather",
        }
    return out


def _upsert(db: Session, loc: Location, rows: Dict[date, dict], existing: Dict[date, LocationWeatherDaily],
            now: datetime) -> int:
    n = 0
    for d, v in rows.items():
        row = existing.get(d)
        if row is None:
            row = LocationWeatherDaily(organization_id=loc.organization_id, location_id=loc.id, date=d)
            db.add(row)
            existing[d] = row
        for k in ("temp_max_f", "temp_min_f", "precip_prob", "precip_mm", "weather_code", "source"):
            setattr(row, k, v.get(k))
        row.fetched_at = now
        n += 1
    return n


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def ensure_weather(db: Session, loc: Location, hist_start: date, end: date, today: date,
                   nasa_transport: Optional[httpx.BaseTransport] = None,
                   owm_transport: Optional[httpx.BaseTransport] = None,
                   now: Optional[datetime] = None) -> Dict[date, dict]:
    """
    Make sure location_weather_daily covers history [hist_start, today-1] and, with an OpenWeather key, the days
    ahead; return everything stored for [hist_start, end] as date -> row dict. Never raises.
    """
    now = now or datetime.now(timezone.utc)
    hist_start = min(hist_start, today - timedelta(days=MIN_HISTORY_DAYS))
    rows = db.query(LocationWeatherDaily).filter(
        LocationWeatherDaily.location_id == loc.id,
        LocationWeatherDaily.date >= hist_start, LocationWeatherDaily.date <= end).all()
    existing = {r.date: r for r in rows}
    if loc.latitude is not None and loc.longitude is not None:
        changed = False
        # 1. history from NASA POWER: days with no NASA row yet (a forecast row for a past day is replaced by the observation)
        need = [hist_start + timedelta(days=i) for i in range((today - timedelta(days=1) - hist_start).days + 1)
                if existing.get(hist_start + timedelta(days=i)) is None
                or existing[hist_start + timedelta(days=i)].source != "nasa_power"]
        last_nasa = max((_as_utc(r.fetched_at) for r in rows if r.source == "nasa_power" and r.fetched_at),
                        default=None)
        fetched_today = last_nasa is not None and last_nasa.date() == now.date()
        old_gap = any(d <= today - timedelta(days=NASA_LATENCY_DAYS) for d in need)
        if need and (old_gap or not fetched_today):
            try:
                got = fetch_nasa_history(loc.latitude, loc.longitude, min(need), max(need), nasa_transport)
                changed |= bool(_upsert(db, loc, {d: v for d, v in got.items() if d in set(need)}, existing, now))
            except Exception as exc:          # offline, rate limited, bad response: fall back to what is cached
                logger.warning("[Weather] NASA POWER fetch failed for location %s: %s", loc.id, type(exc).__name__)
        # 2. forecast from OpenWeather, once per store per day
        key = settings.OPENWEATHER_API_KEY
        if key and end >= today:
            last_owm = max((_as_utc(r.fetched_at) for r in rows if r.source == "openweather" and r.fetched_at),
                           default=None)
            if last_owm is None or last_owm.date() != now.date():
                try:
                    got = fetch_openweather_forecast(loc.latitude, loc.longitude, key, owm_transport)
                    changed |= bool(_upsert(db, loc, {d: v for d, v in got.items() if d > today and d <= end},
                                            existing, now))
                except Exception as exc:
                    logger.warning("[Weather] OpenWeather fetch failed for location %s: %s", loc.id, type(exc).__name__)
        if changed:
            try:
                db.commit()
            except Exception:
                db.rollback()
                logger.warning("[Weather] could not cache weather for location %s", loc.id)
                return {d: _row(r) for d, r in existing.items() if hist_start <= d <= end}
    return {d: _row(r) for d, r in existing.items() if hist_start <= d <= end}


def _row(r: LocationWeatherDaily) -> dict:
    return {"temp_max_f": r.temp_max_f, "temp_min_f": r.temp_min_f, "precip_prob": r.precip_prob,
            "precip_mm": r.precip_mm, "weather_code": r.weather_code, "source": r.source}


def geocode_zip(zip_code: str, country: str = "US",
                transport: Optional[httpx.BaseTransport] = None) -> Optional[dict]:
    """Coordinates for a US ZIP or Indian PIN code from zippopotam.us (free, no key). None when not found or offline."""
    cc = "IN" if (country or "").upper() == "IN" else "US"
    z = (zip_code or "").strip().split("-")[0].replace(" ", "")
    if not z.isalnum():
        return None
    try:
        with _client(transport) as c:
            r = c.get(f"{ZIP_URL}/{cc}/{z}")
            if r.status_code != 200:
                return None
            place = (r.json().get("places") or [None])[0]
        if not place:
            return None
        return {"latitude": round(float(place["latitude"]), 4), "longitude": round(float(place["longitude"]), 4),
                "place": place.get("place name"), "state": place.get("state abbreviation") or place.get("state")}
    except Exception as exc:
        logger.warning("[Weather] ZIP lookup failed: %s", type(exc).__name__)
        return None
