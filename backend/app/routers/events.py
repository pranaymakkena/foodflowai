"""
Local events near a store (rules in app.local_events). The forecast reads them through effective_forecasts, so
prep, buying, staffing and offers all follow.
  GET    /events/sources                       which import sources are set up on this server
  GET    /events?location_id=&days=            upcoming and recent events with their effect, plus calibration
  POST   /events                               add an event by hand (owner, admin, manager)
  PUT    /events/{id}
  DELETE /events/{id}
  POST   /events/import?location_id=&provider= import the next 30 days within 5 km (Ticketmaster or PredictHQ)
"""
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from app import local_events as le
from app.access import get_location_or_404
from app.database import get_db
from app.middleware import CurrentUser, RoleRequired
from app.models.db_models import AuditLog, LocalEvent, User
from app.us_calendar import local_today

router = APIRouter(prefix="/events", tags=["local events"])
MANAGERS = ("owner", "admin", "manager")
TRANSPORT = None          # tests set an httpx.MockTransport here


class EventIn(BaseModel):
    location_id: int
    name: str = Field(min_length=1, max_length=200)
    category: str = "other"
    start_date: date
    end_date: Optional[date] = None
    daypart: str = "all_day"
    expected_attendance: Optional[int] = Field(default=None, ge=0, le=2_000_000)
    distance_km: Optional[float] = Field(default=None, ge=0, le=100)
    impact_pct: Optional[float] = Field(default=None, ge=-90, le=300)
    venue: Optional[str] = Field(default=None, max_length=200)
    is_active: bool = True

    @field_validator("category")
    @classmethod
    def _cat(cls, v):
        v = (v or "other").strip().lower()
        if v not in le.CATEGORIES:
            raise ValueError(f"category must be one of {', '.join(le.CATEGORIES)}")
        return v

    @field_validator("daypart")
    @classmethod
    def _dp(cls, v):
        v = (v or "all_day").strip().lower()
        if v not in le.DAYPARTS:
            raise ValueError(f"daypart must be one of {', '.join(le.DAYPARTS)}")
        return v

    @model_validator(mode="after")
    def _dates(self):
        self.end_date = self.end_date or self.start_date
        if self.end_date < self.start_date:
            raise ValueError("The end date is before the start date.")
        if (self.end_date - self.start_date).days >= le.MAX_EVENT_DAYS:
            raise ValueError(f"An event can last at most {le.MAX_EVENT_DAYS} days.")
        return self


def _out(e: LocalEvent, calibration: float) -> dict:
    impact, how = le.event_impact(e, calibration)
    return {"id": e.id, "location_id": e.location_id, "name": e.name, "category": e.category,
            "start_date": e.start_date, "end_date": e.end_date, "daypart": e.daypart or "all_day",
            "expected_attendance": e.expected_attendance, "distance_km": e.distance_km, "impact_pct": e.impact_pct,
            "effect_pct": round(impact * 100, 1), "effect_source": how, "venue": e.venue, "url": e.url,
            "source": e.source, "is_active": bool(e.is_active), "measured_lift_pct": e.measured_lift_pct,
            "too_far": e.impact_pct is None and le.distance_factor(e.distance_km) == 0}


def _get(db: Session, user: User, event_id: int) -> LocalEvent:
    e = db.query(LocalEvent).filter(LocalEvent.id == event_id, LocalEvent.organization_id == user.organization_id).first()
    if e is None:
        raise HTTPException(status_code=404, detail="Event not found")
    get_location_or_404(db, user, e.location_id)
    return e


@router.get("/sources")
def get_sources(current_user: User = Depends(CurrentUser())):
    return le.sources()


@router.get("")
def list_events(location_id: int, days: int = Query(60, ge=7, le=365), past_days: int = Query(90, ge=0, le=400),
                current_user: User = Depends(CurrentUser()), db: Session = Depends(get_db)):
    loc = get_location_or_404(db, current_user, location_id)
    today = local_today(loc.timezone)
    if le.update_measured_lifts(db, current_user.organization_id, loc.id, today):
        db.commit()
    cal, used = le.store_calibration(db, current_user.organization_id, loc.id)
    rows = db.query(LocalEvent).filter(LocalEvent.organization_id == current_user.organization_id,
                                       LocalEvent.location_id == loc.id,
                                       LocalEvent.end_date >= today - timedelta(days=past_days),
                                       LocalEvent.start_date <= today + timedelta(days=days)) \
        .order_by(LocalEvent.start_date, LocalEvent.name).all()
    items = [_out(e, cal) for e in rows]
    return {"today": today, "upcoming": [x for x in items if x["end_date"] >= today],
            "past": [x for x in reversed(items) if x["end_date"] < today],
            "calibration": {"factor": cal, "events_used": used, "needed": le.MIN_CALIBRATION_EVENTS,
                            "has_location": loc.latitude is not None and loc.longitude is not None}}


def _apply(e: LocalEvent, req: EventIn):
    e.location_id, e.name, e.category = req.location_id, req.name.strip(), req.category
    e.start_date, e.end_date, e.daypart = req.start_date, req.end_date, req.daypart
    e.expected_attendance, e.distance_km, e.impact_pct = req.expected_attendance, req.distance_km, req.impact_pct
    e.venue, e.is_active = (req.venue or "").strip() or None, req.is_active


@router.post("")
def add_event(req: EventIn, current_user: User = Depends(RoleRequired(*MANAGERS)), db: Session = Depends(get_db)):
    get_location_or_404(db, current_user, req.location_id)
    e = LocalEvent(organization_id=current_user.organization_id, source="manual", created_by_user_id=current_user.id)
    _apply(e, req)
    db.add(e)
    db.flush()
    db.add(AuditLog(organization_id=e.organization_id, user_id=current_user.id, action="event_added",
                    entity_type="LocalEvent", entity_id=e.id))
    db.commit()
    return _out(e, le.store_calibration(db, e.organization_id, e.location_id)[0])


@router.put("/{event_id}")
def update_event(event_id: int, req: EventIn, current_user: User = Depends(RoleRequired(*MANAGERS)),
                 db: Session = Depends(get_db)):
    e = _get(db, current_user, event_id)
    get_location_or_404(db, current_user, req.location_id)
    _apply(e, req)
    if e.end_date >= date.today():
        e.measured_lift_pct = None
    db.commit()
    return _out(e, le.store_calibration(db, e.organization_id, e.location_id)[0])


@router.delete("/{event_id}")
def delete_event(event_id: int, current_user: User = Depends(RoleRequired(*MANAGERS)), db: Session = Depends(get_db)):
    e = _get(db, current_user, event_id)
    db.delete(e)
    db.add(AuditLog(organization_id=current_user.organization_id, user_id=current_user.id, action="event_deleted",
                    entity_type="LocalEvent", entity_id=event_id))
    db.commit()
    return {"deleted": event_id}


@router.post("/import")
def import_events(location_id: int, provider: str, current_user: User = Depends(RoleRequired(*MANAGERS)),
                  db: Session = Depends(get_db)):
    loc = get_location_or_404(db, current_user, location_id)
    src = next((s for s in le.sources() if s["provider"] == provider), None)
    if src is None:
        raise HTTPException(status_code=400, detail="Unknown event source")
    if not src["configured"]:
        raise HTTPException(status_code=503, detail=f"{src['name']} isn't set up on this server yet.")
    if loc.latitude is None or loc.longitude is None:
        raise HTTPException(status_code=409, detail="Add the store's address with map position in Settings first.")
    today = local_today(loc.timezone)
    try:
        found = le.FETCHERS[provider](loc.latitude, loc.longitude, today, today + timedelta(days=le.IMPORT_DAYS),
                                      transport=TRANSPORT)
    except (le.EventSourceError, Exception) as exc:   # network errors included
        raise HTTPException(status_code=502, detail=f"Could not get events: {exc}")
    existing = {e.external_id: e for e in db.query(LocalEvent).filter(
        LocalEvent.organization_id == current_user.organization_id, LocalEvent.location_id == loc.id,
        LocalEvent.external_id.in_([f["external_id"] for f in found] or [""])).all()}
    added = updated = 0
    for f in found:
        e = existing.get(f["external_id"])
        if e is None:
            e = LocalEvent(organization_id=current_user.organization_id, location_id=loc.id,
                           created_by_user_id=current_user.id, is_active=True, daypart="all_day")
            db.add(e)
            added += 1
        else:
            updated += 1
        # A re-import refreshes the facts but keeps the manager's own choices (impact, part of day, on/off)
        for k in ("name", "category", "start_date", "end_date", "venue", "distance_km", "expected_attendance",
                  "url", "source", "external_id"):
            setattr(e, k, f[k])
    db.add(AuditLog(organization_id=current_user.organization_id, user_id=current_user.id, action="events_imported",
                    entity_type="Location", entity_id=loc.id))
    db.commit()
    return {"provider": provider, "found": len(found), "added": added, "updated": updated}
