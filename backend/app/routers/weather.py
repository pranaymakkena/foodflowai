"""
Weather helpers for store setup.

  GET /weather/geocode?zip_code=&country=   latitude and longitude for a US ZIP or Indian PIN code
  GET /weather/{location_id}                 weather stored for a store and whether a live forecast key is configured
"""
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.access import get_location_or_404
from app.config import settings
from app.database import get_db
from app.markets import org_market
from app.middleware import CurrentUser
from app.models.db_models import LocationWeatherDaily, User
from app.us_calendar import local_today
from app.weather import geocode_zip

router = APIRouter(prefix="/weather", tags=["weather"])


@router.get("/geocode")
def geocode(zip_code: str, country: Optional[str] = None,
            current_user: User = Depends(CurrentUser()), db: Session = Depends(get_db)):
    """Look up coordinates for a ZIP / PIN code. Defaults to the account's own country."""
    cc = country or org_market(db, current_user.organization_id)
    found = geocode_zip(zip_code, cc)
    if not found:
        raise HTTPException(status_code=404, detail="Couldn't find coordinates for that code. Enter latitude and longitude by hand.")
    return found


@router.get("/{location_id}")
def location_weather(location_id: int, days: int = 14,
                     current_user: User = Depends(CurrentUser()), db: Session = Depends(get_db)):
    loc = get_location_or_404(db, current_user, location_id)
    today = local_today(loc.timezone)
    days = min(max(days, 1), 60)
    rows = db.query(LocationWeatherDaily).filter(
        LocationWeatherDaily.location_id == loc.id,
        LocationWeatherDaily.date >= today - timedelta(days=days)).order_by(LocationWeatherDaily.date).all()
    total = db.query(LocationWeatherDaily).filter(LocationWeatherDaily.location_id == loc.id).count()
    mode = ("none" if loc.latitude is None or loc.longitude is None
            else "forecast" if settings.OPENWEATHER_API_KEY else "history_only")
    return {
        "location_id": loc.id, "has_coordinates": loc.latitude is not None and loc.longitude is not None,
        "mode": mode, "live_forecast_configured": bool(settings.OPENWEATHER_API_KEY), "stored_days": total,
        "days": [{"date": r.date.isoformat(), "temp_max_f": r.temp_max_f, "temp_min_f": r.temp_min_f,
                  "precip_prob": r.precip_prob, "precip_mm": r.precip_mm, "source": r.source} for r in rows],
    }
