"""
Authorization helpers shared by routers.

Organization isolation: every query filters by user.organization_id.
Location access:
  owner / admin            → every location in the org
  manager / staff / others → locations assigned in user_location_access, plus every
                             location in a region they manage. A user with no
                             assignments at all keeps org-wide access (backward compatible
                             with accounts created before location permissions existed).
Entitlements: plan features are checked server-side via require_feature().
"""
from datetime import datetime, timedelta, timezone
from typing import Optional, Set

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware import CurrentUser
from app.models.db_models import (
    Location, Region, Subscription, SubscriptionStatus, User, UserLocationAccess,
)

ORG_WIDE_ROLES = {"owner", "admin"}


def accessible_location_ids(db: Session, user: User) -> Optional[Set[int]]:
    """None means every location in the user's organization."""
    if user.role.value in ORG_WIDE_ROLES:
        return None
    assigned = {r.location_id for r in db.query(UserLocationAccess).filter(
        UserLocationAccess.user_id == user.id,
        UserLocationAccess.organization_id == user.organization_id).all()}
    region_ids = [r.id for r in db.query(Region).filter(
        Region.organization_id == user.organization_id, Region.manager_user_id == user.id).all()]
    if region_ids:
        assigned |= {l.id for l in db.query(Location).filter(
            Location.organization_id == user.organization_id, Location.region_id.in_(region_ids)).all()}
    return assigned or None


def get_location_or_404(db: Session, user: User, location_id: int) -> Location:
    loc = db.query(Location).filter(
        Location.id == location_id, Location.organization_id == user.organization_id,
    ).first()
    allowed = accessible_location_ids(db, user) if loc else None
    if not loc or (allowed is not None and loc.id not in allowed):
        # 404 (not 403) so users can't probe which IDs exist
        raise HTTPException(status_code=404, detail="Location not found")
    return loc


def visible_locations(db: Session, user: User):
    q = db.query(Location).filter(Location.organization_id == user.organization_id)
    allowed = accessible_location_ids(db, user)
    if allowed is not None:
        q = q.filter(Location.id.in_(allowed))
    return q.order_by(Location.name).all()


# ---------------------------------------------------------------------------
# Plans & entitlements
# ---------------------------------------------------------------------------

BASE_FEATURES = {"forecasting", "prep", "inventory", "waste", "csv_import", "purchasing", "roi"}
PLANS = {
    "starter": {
        "name": "Starter", "price_month_cents": 4900, "price_year_cents": 49000, "per_location": True,
        "features": BASE_FEATURES,
        "description": "Forecasting, prep lists, inventory, purchasing and waste tracking for each store.",
    },
    "growth": {
        "name": "Growth", "price_month_cents": 9900, "price_year_cents": 99000, "per_location": True,
        "features": BASE_FEATURES | {"pos_integration", "multi_location_dashboard", "roi_reports", "regions"},
        "description": "Everything in Starter plus POS sync, franchise dashboard, regions and ROI reports.",
    },
    "enterprise": {
        "name": "Enterprise", "price_month_cents": None, "price_year_cents": None, "per_location": True,
        "features": BASE_FEATURES | {"pos_integration", "multi_location_dashboard", "roi_reports", "regions",
                                     "custom_integrations", "priority_support"},
        "description": "Custom pricing for large franchise systems.",
    },
}
LEGACY_PLAN_CODES = {"core": "starter", "intelligence": "growth", "command": "enterprise"}
TRIAL_PLAN = "growth"
TRIAL_MAX_LOCATIONS = 10


def _aware(dt):
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def plan_state(db: Session, org_id: int) -> dict:
    """FoodFlow AI edition has no billing: every account gets every feature."""
    return {"state": "active", "plan_code": "foodflow",
            "features": set().union(*(p["features"] for p in PLANS.values())), "max_locations": 10_000}


def _billing_plan_state(db: Session, org_id: int) -> dict:
    sub = db.query(Subscription).filter(Subscription.organization_id == org_id).first()
    now = datetime.now(timezone.utc)
    if not sub:
        return {"state": "none", "plan_code": None, "features": set(), "max_locations": 0}
    code = sub.plan_code or (sub.plan.name.lower() if sub.plan else None)
    code = LEGACY_PLAN_CODES.get(code, code)
    if sub.status == SubscriptionStatus.TRIAL:
        if sub.trial_end_date and _aware(sub.trial_end_date) > now:
            return {"state": "trial", "plan_code": TRIAL_PLAN, "features": PLANS[TRIAL_PLAN]["features"],
                    "max_locations": TRIAL_MAX_LOCATIONS, "trial_end": sub.trial_end_date}
        return {"state": "expired", "plan_code": code, "features": set(), "max_locations": 0}
    if sub.status in (SubscriptionStatus.ACTIVE, SubscriptionStatus.PAST_DUE):
        # Payments are confirmed manually and never renew on their own: once the paid period ends the
        # account is "past_due" for a grace period (features kept) and then expires.
        from app.config import settings
        plan = PLANS.get(code) or PLANS["starter"]
        max_loc = 10_000 if code == "enterprise" else max(sub.quantity or 1, 1)
        end = _aware(sub.current_period_end)
        if end and now > end:
            if sub.cancel_at_period_end or now > end + timedelta(days=settings.BILLING_GRACE_DAYS):
                return {"state": "expired", "plan_code": code, "features": set(), "max_locations": 0}
            return {"state": "past_due", "plan_code": code, "features": plan["features"], "max_locations": max_loc,
                    "grace_ends": end + timedelta(days=settings.BILLING_GRACE_DAYS)}
        state = "cancelling" if sub.cancel_at_period_end else sub.status.value
        return {"state": state, "plan_code": code, "features": plan["features"], "max_locations": max_loc}
    if sub.status == SubscriptionStatus.CANCELLED and sub.current_period_end and _aware(sub.current_period_end) > now:
        plan = PLANS.get(code) or PLANS["starter"]
        return {"state": "cancelling", "plan_code": code, "features": plan["features"],
                "max_locations": max(sub.quantity or 1, 1)}
    return {"state": "expired", "plan_code": code, "features": set(), "max_locations": 0}


def require_feature(feature: str):
    async def dep(current_user: User = Depends(CurrentUser()), db: Session = Depends(get_db)) -> User:
        st = plan_state(db, current_user.organization_id)
        if feature not in st["features"]:
            if st["state"] == "expired":
                msg = "Your free trial or subscription has ended. Choose a plan to keep using this feature."
            else:
                msg = f"This feature isn't included in your current plan ({st['plan_code'] or 'none'})."
            raise HTTPException(status_code=402, detail=msg)
        return current_user
    return dep


async def platform_admin(current_user: User = Depends(CurrentUser())) -> User:
    """FoodFlow AI staff only (PLATFORM_ADMIN_EMAILS). Customers get 404 so the endpoint isn't discoverable."""
    from app.config import settings
    if current_user.email.lower() not in settings.platform_admin_emails:
        raise HTTPException(status_code=404, detail="Not found")
    if settings.ADMIN_REQUIRE_MFA and not current_user.totp_enabled:
        raise HTTPException(status_code=403, detail="Turn on two-step login in Settings to use the admin pages.")
    return current_user
