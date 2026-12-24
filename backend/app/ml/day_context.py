"""
Per-day context for the forecast model: holidays (US or India) and weather.

Weather features (all in the store's own units where it matters for display; the model sees Fahrenheit and mm):
  temp_max_f   daily high
  precip_mm    daily precipitation
  is_rainy     1 when precip_mm >= RAIN_MM or the forecast chance of rain is >= RAIN_PROB, else 0

Where a day has no real weather (a date beyond the 5-day forecast, a store without coordinates, an API outage),
the model gets the store's seasonal norm for that time of year instead: the mean over the same calendar window
(+/- 10 days) in the weather history, or the last 28 known days when there is less than a year of history.
With no weather at all, the three features are missing (NaN) for every row and the model ignores them.

mode:  "forecast"  real forecast available for at least one target day
       "seasonal"  history only; target days use seasonal norms
       "none"      no weather data for this store
"""
from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Dict, List, Optional

import numpy as np

from app.markets import current_market, holiday_flags

RAIN_MM = 2.0
RAIN_PROB = 0.6              # forecast chance of rain that counts as a rainy day
NOTABLE_RAIN_PROB = 0.5      # shown as a tag
HOT_F = 90.0
COLD_F = 32.0
CLIMATE_WINDOW_DAYS = 10
CLIMATE_MIN_SAMPLES = 5

WEATHER_FEATURES = ["temp_max_f", "precip_mm", "is_rainy"]
HOLIDAY_FEATURES = ["is_holiday", "is_holiday_eve"]


def _real(w: Optional[dict]) -> bool:
    return bool(w) and w.get("temp_max_f") is not None


def _rainy(w: dict) -> float:
    mm, prob = w.get("precip_mm"), w.get("precip_prob")
    if (mm is not None and mm >= RAIN_MM) or (prob is not None and prob >= RAIN_PROB):
        return 1.0
    return 0.0


def fmt_temp(f: float, market: str) -> str:
    return f"{(f - 32) * 5 / 9:.0f}°C" if market == "IN" else f"{f:.0f}°F"


class DayContext:
    def __init__(self, weather: Optional[Dict[date, dict]] = None, market: Optional[str] = None):
        self.market = market or current_market()
        self.weather: Dict[date, dict] = {d: w for d, w in (weather or {}).items() if _real(w)}
        self._flags: Dict[date, dict] = {}
        self._clim: Dict[date, Optional[dict]] = {}
        obs = [(d, w) for d, w in self.weather.items() if w.get("source") != "openweather"]
        self._obs_doy = np.array([d.timetuple().tm_yday for d, _ in obs], dtype=int)
        self._obs_t = np.array([w["temp_max_f"] for _, w in obs], dtype=float)
        self._obs_mm = np.array([w.get("precip_mm") if w.get("precip_mm") is not None else np.nan for _, w in obs],
                                dtype=float)
        self._obs_rain = np.array([_rainy(w) for _, w in obs], dtype=float)
        self._obs_dates = [d for d, _ in obs]
        self.mode = "none" if not self.weather else "seasonal"

    # -- holidays ---------------------------------------------------------------------------------
    def flags(self, d: date) -> dict:
        f = self._flags.get(d)
        if f is None:
            f = self._flags[d] = holiday_flags(d, self.market)
        return f

    # -- weather ----------------------------------------------------------------------------------
    def mark_targets(self, targets: List[date]) -> None:
        """Set mode from the days being forecast: 'forecast' if any has a real forecast from OpenWeather."""
        if not self.weather:
            self.mode = "none"
        elif any(self.weather.get(t, {}).get("source") == "openweather" for t in targets):
            self.mode = "forecast"
        else:
            self.mode = "seasonal"

    def climate(self, d: date) -> Optional[dict]:
        """Seasonal norm for date d from observed history, or None when there is none."""
        if d in self._clim:
            return self._clim[d]
        out = None
        if len(self._obs_t):
            doy = d.timetuple().tm_yday
            diff = np.abs(self._obs_doy - doy)
            diff = np.minimum(diff, 366 - diff)
            m = diff <= CLIMATE_WINDOW_DAYS
            if m.sum() < CLIMATE_MIN_SAMPLES:        # under a year of history: use the most recent four weeks
                last = max(self._obs_dates)
                m = np.array([(last - x).days < 28 for x in self._obs_dates])
            if m.sum() >= 1:
                mm = self._obs_mm[m]
                out = {"temp_max_f": float(self._obs_t[m].mean()),
                       "precip_mm": float(np.nanmean(mm)) if np.isfinite(mm).any() else 0.0,
                       "is_rainy": float(self._obs_rain[m].mean())}
        self._clim[d] = out
        return out

    def weather_features(self, d: date) -> dict:
        w = self.weather.get(d)
        if _real(w):
            return {"temp_max_f": float(w["temp_max_f"]),
                    "precip_mm": float(w["precip_mm"]) if w.get("precip_mm") is not None else 0.0,
                    "is_rainy": _rainy(w)}
        c = self.climate(d)
        if c:
            return dict(c)
        return {"temp_max_f": np.nan, "precip_mm": np.nan, "is_rainy": np.nan}

    def typical(self, d: date) -> Optional[dict]:
        """Seasonal-norm weather for d, used to measure how much today's weather moves the forecast."""
        return self.climate(d)

    def features(self, d: date) -> dict:
        f = self.flags(d)
        return {"is_holiday": int(f["is_holiday"]), "is_holiday_eve": int(f["is_holiday_eve"]),
                **self.weather_features(d)}

    # -- display ----------------------------------------------------------------------------------
    def notable_weather(self, d: date) -> Optional[str]:
        """'rain' | 'hot' | 'cold' for real weather worth flagging, else None. Seasonal norms never flag."""
        w = self.weather.get(d)
        if not _real(w):
            return None
        if (w.get("precip_prob") or 0) >= NOTABLE_RAIN_PROB or (w.get("precip_mm") or 0) >= RAIN_MM:
            return "rain"
        if w["temp_max_f"] >= HOT_F:
            return "hot"
        if w["temp_max_f"] <= COLD_F:
            return "cold"
        return None

    def weather_tag(self, d: date) -> Optional[str]:
        kind = self.notable_weather(d)
        if not kind:
            return None
        w = self.weather[d]
        if kind == "rain":
            if w.get("precip_prob") is not None:
                return f"Rain {round(w['precip_prob'] * 100)}%"
            return f"Rain {w['precip_mm']:.0f} mm"
        return f"{'Hot' if kind == 'hot' else 'Cold'} {fmt_temp(w['temp_max_f'], self.market)}"

    def holiday_tag(self, d: date) -> Optional[str]:
        f = self.flags(d)
        if f["is_holiday"]:
            return f"Holiday: {f['holiday_name']}"
        if f["is_holiday_eve"]:
            return f"Holiday eve: {f['next_holiday_name']}"
        return None

    def info(self, d: date) -> dict:
        """What the /forecast header shows for a day."""
        f = self.flags(d)
        w = self.weather.get(d)
        wx = None
        if _real(w):
            wx = {"temp_max_f": w["temp_max_f"], "temp_min_f": w.get("temp_min_f"),
                  "precip_prob": w.get("precip_prob"), "precip_mm": w.get("precip_mm"),
                  "weather_code": w.get("weather_code"), "source": w.get("source"),
                  "is_forecast": w.get("source") == "openweather", "kind": self.notable_weather(d),
                  "label": f"{fmt_temp(w['temp_max_f'], self.market)}"
                           + (f" · {round(w['precip_prob'] * 100)}% rain" if w.get("precip_prob") is not None else
                              (f" · {w['precip_mm']:.0f} mm rain" if (w.get("precip_mm") or 0) >= 0.5 else ""))}
        else:
            c = self.climate(d)
            if c:
                wx = {"temp_max_f": round(c["temp_max_f"], 1), "temp_min_f": None, "precip_prob": None,
                      "precip_mm": round(c["precip_mm"], 2), "weather_code": None, "source": "seasonal",
                      "is_forecast": False, "kind": None,
                      "label": f"{fmt_temp(c['temp_max_f'], self.market)} (seasonal norm)"}
        tags = [t for t in (self.holiday_tag(d), self.weather_tag(d)) if t]
        return {"date": d.isoformat(), "is_holiday": f["is_holiday"], "is_holiday_eve": f["is_holiday_eve"],
                "holiday_name": f["holiday_name"], "next_holiday_name": f["next_holiday_name"],
                "weather": wx, "tags": tags}

    def summary(self, targets: List[date]) -> dict:
        n_fc = sum(1 for t in targets if self.weather.get(t, {}).get("source") == "openweather")
        return {"mode": self.mode, "history_days": len(self._obs_dates), "forecast_days": n_fc,
                "label": {"forecast": "NASA POWER history + OpenWeather forecast",
                          "seasonal": "NASA POWER history, seasonal norms for the forecast days (no live weather forecast)",
                          "none": "No weather source for this store (add coordinates in Settings): seasonal mode"}[self.mode]}
