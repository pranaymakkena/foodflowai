"""
Background jobs: automatic forecast retraining, and automatic syncing of Clover stores (Clover has no order
webhook, so every connected store is synced every CLOVER_AUTO_SYNC_HOURS, before forecasts are checked).

Forecast retraining: a background thread in the API process checks every CHECK_MINUTES. A store is due when it has sales in the last
28 days, its plan includes forecasting, and either its latest forecast run is older than AUTO_FORECAST_HOURS, it has
never been forecast, or drift was detected (app.routers.forecast_quality.location_drift) and the last run is more
than DRIFT_RETRAIN_HOURS old. Due stores are run one at a time through the same job runner as the Forecast page
(app.routers.forecast._run_job), on behalf of the organization's owner, so a store already being forecast is skipped.
"""
import logging
import random
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import List, Tuple

from sqlalchemy import func

from app.config import settings

logger = logging.getLogger("uvicorn.error")
CHECK_MINUTES = 30
DRIFT_RETRAIN_HOURS = 6
_started = False
_last_check = None


def _aware(dt):
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def due_locations(db, now: datetime) -> List[Tuple[int, int, int, str]]:
    """[(org_id, location_id, user_id, reason)]"""
    from app.access import plan_state
    from app.models.db_models import ForecastJob, ForecastRun, ItemSale, Location, User, UserRole
    from app.routers.forecast_quality import location_drift
    from app.us_calendar import local_today
    hours = settings.AUTO_FORECAST_HOURS
    if hours <= 0:
        return []
    active = db.query(ItemSale.organization_id, ItemSale.location_id).filter(
        ItemSale.sale_date >= (now - timedelta(days=28)).date()).distinct().all()
    out = []
    for org_id, loc_id in active:
        if "forecasting" not in plan_state(db, org_id)["features"]:
            continue
        busy = db.query(ForecastJob).filter(ForecastJob.location_id == loc_id,
                                            ForecastJob.status.in_(("queued", "running"))).first()
        if busy and now - _aware(busy.started_at or busy.created_at) < timedelta(minutes=15):
            continue
        last = db.query(func.max(ForecastRun.created_at)).filter(ForecastRun.location_id == loc_id).scalar()
        last = _aware(last)
        reason = None
        if last is None:
            reason = "first forecast"
        elif now - last >= timedelta(hours=hours):
            reason = "scheduled"
        elif now - last >= timedelta(hours=DRIFT_RETRAIN_HOURS):
            loc = db.query(Location).filter(Location.id == loc_id).first()
            if loc and location_drift(db, org_id, loc_id, local_today(loc.timezone))["status"] == "drift":
                reason = "drift"
        if not reason:
            continue
        user = db.query(User).filter(User.organization_id == org_id, User.is_active.isnot(False),
                                     User.role.in_((UserRole.OWNER, UserRole.ADMIN))).order_by(User.id).first()
        if user:
            out.append((org_id, loc_id, user.id, reason))
    return out


def run_once() -> int:
    """Queue and run every due store. Returns how many were run."""
    from app.database import SessionLocal
    from app.models.db_models import ForecastJob
    from app.routers.forecast import _run_job
    db = SessionLocal()
    try:
        due = due_locations(db, datetime.now(timezone.utc))
        jobs = []
        for org_id, loc_id, user_id, reason in due:
            job = ForecastJob(organization_id=org_id, location_id=loc_id, user_id=user_id, horizon_days=14,
                              status="queued")
            db.add(job)
            db.commit()
            jobs.append((job.id, loc_id, reason))
    finally:
        db.close()
    for job_id, loc_id, reason in jobs:
        logger.info("[Scheduler] forecasting location %s (%s)", loc_id, reason)
        _run_job(job_id)
    return len(jobs)


def is_running() -> bool:
    return _started


def last_check_at():
    return _last_check


def _loop():
    global _last_check
    time.sleep(random.uniform(60, 180))          # let the app start; spread out several workers
    while True:
        try:
            run_once()
        except Exception:                        # never kill the thread
            logger.exception("[Scheduler] forecast refresh failed")
        _last_check = datetime.now(timezone.utc)
        time.sleep(CHECK_MINUTES * 60)


def start() -> None:
    global _started
    if _started or settings.ENVIRONMENT == "test" or (settings.AUTO_FORECAST_HOURS <= 0
                                                       and settings.CLOVER_AUTO_SYNC_HOURS <= 0):
        return
    _started = True
    threading.Thread(target=_loop, name="forecast-scheduler", daemon=True).start()
    logger.info("[Scheduler] forecast refresh every %sh, Clover sync every %sh", settings.AUTO_FORECAST_HOURS,
                settings.CLOVER_AUTO_SYNC_HOURS)
