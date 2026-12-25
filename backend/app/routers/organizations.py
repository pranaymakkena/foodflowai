"""
Organization and location management.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.db_models import Organization, Location, User, UserRole, AuditLog, Region, UserLocationAccess
from app.access import accessible_location_ids, plan_state
from pydantic import BaseModel
from typing import List
from sqlalchemy import func
from app.schemas.organizations import (
    OrganizationOut, OrganizationUpdate, LocationCreate, LocationOut,
    UserInviteRequest, UserInviteResponse, RegionCreate, RegionOut,
)
from app.middleware import CurrentUser, RoleRequired, TenantAware
from app.auth import hash_password
import secrets

router = APIRouter(prefix="/organizations", tags=["organizations"])


@router.get("/me", response_model=OrganizationOut)
def get_my_organization(
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db)
):
    """Get current user's organization."""
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    
    return org


def _check_analog(db, org_id: int, analog_id, self_id):
    """The analog store must be another store in the same organization."""
    if analog_id is None:
        return
    if self_id is not None and analog_id == self_id:
        raise HTTPException(status_code=400, detail="A location can't be its own analog.")
    ok = db.query(Location.id).filter(Location.id == analog_id, Location.organization_id == org_id).first()
    if not ok:
        raise HTTPException(status_code=404, detail="Analog location not found.")


@router.post("/{org_id}/locations", response_model=LocationOut)
def create_location(
    org_id: int,
    req: LocationCreate,
    current_user: User = Depends(RoleRequired("owner", "admin")),
    db: Session = Depends(get_db)
):
    """Create a new location for the organization."""
    # Verify user has access to this organization
    if current_user.organization_id != org_id:
        raise HTTPException(status_code=403, detail="Access denied")
    st = plan_state(db, org_id)
    count = db.query(Location).filter(Location.organization_id == org_id).count()
    if count >= st["max_locations"]:
        raise HTTPException(status_code=402, detail=(
            f"Your plan covers {st['max_locations']} location(s). Update your subscription to add more."
            if st["max_locations"] else "Your trial or subscription has ended. Choose a plan to add locations."))
    
    _check_analog(db, org_id, req.analog_location_id, None)
    data = req.model_dump()
    if data.get("analog_scale_factor") is None:
        data["analog_scale_factor"] = 1.0
    if "timezone" not in req.model_fields_set:
        # No time zone sent: use the organization's market default (India → IST), not the US default
        from app.markets import market_info, org_market
        data["timezone"] = market_info(org_market(db, org_id))["timezone"]
    location = Location(
        organization_id=org_id,
        **data
    )
    db.add(location)
    
    # Log action
    audit_log = AuditLog(
        organization_id=org_id,
        user_id=current_user.id,
        action="create_location",
        entity_type="Location",
    )
    db.add(audit_log)
    db.commit()
    db.refresh(location)
    
    return location


@router.get("/{org_id}/locations", response_model=list[LocationOut])
def list_locations(
    org_id: int,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db)
):
    """List all locations for an organization."""
    # Verify access
    if current_user.organization_id != org_id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    q = db.query(Location).filter(Location.organization_id == org_id)
    allowed = accessible_location_ids(db, current_user)
    if allowed is not None:
        q = q.filter(Location.id.in_(allowed))
    return q.all()


@router.get("/{org_id}/locations/{location_id}", response_model=LocationOut)
def get_location(
    org_id: int,
    location_id: int,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db)
):
    """Get a specific location."""
    if current_user.organization_id != org_id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    location = db.query(Location).filter(
        Location.id == location_id,
        Location.organization_id == org_id
    ).first()
    
    allowed = accessible_location_ids(db, current_user)
    if not location or (allowed is not None and location.id not in allowed):
        raise HTTPException(status_code=404, detail="Location not found")
    
    return location


@router.put("/{org_id}/locations/{location_id}", response_model=LocationOut)
def update_location(
    org_id: int,
    location_id: int,
    req: LocationCreate,
    current_user: User = Depends(RoleRequired("owner", "admin")),
    db: Session = Depends(get_db)
):
    """Update a location."""
    if current_user.organization_id != org_id:
        raise HTTPException(status_code=403, detail="Access denied")
    
    location = db.query(Location).filter(
        Location.id == location_id,
        Location.organization_id == org_id
    ).first()
    
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    # Only fields that were sent change, so older clients that don't know the analog fields can't reset them
    changes = req.model_dump(exclude_unset=True)
    if changes.get("analog_scale_factor") is None:
        changes.pop("analog_scale_factor", None)
    if "analog_location_id" in changes:
        _check_analog(db, org_id, changes["analog_location_id"], location_id)
    for key, value in changes.items():
        setattr(location, key, value)
    
    # Log action
    audit_log = AuditLog(
        organization_id=org_id,
        user_id=current_user.id,
        action="update_location",
        entity_type="Location",
        entity_id=location_id,
    )
    db.add(audit_log)
    db.commit()
    db.refresh(location)
    
    return location


ROLE_ALIASES = {"staff": "kitchen_staff"}
PRIVILEGED_ROLES = {"owner", "admin"}


def _parse_role(raw: str) -> UserRole:
    try:
        return UserRole(ROLE_ALIASES.get(raw, raw))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid role. Use owner, admin, manager or staff.")


def _set_locations(db, org_id: int, user_id: int, location_ids):
    if location_ids is None:
        return
    valid = {l.id for l in db.query(Location).filter(Location.organization_id == org_id,
                                                     Location.id.in_(location_ids)).all()}
    if set(location_ids) - valid:
        raise HTTPException(status_code=404, detail="One or more locations were not found")
    db.query(UserLocationAccess).filter(UserLocationAccess.user_id == user_id).delete()
    for lid in valid:
        db.add(UserLocationAccess(organization_id=org_id, user_id=user_id, location_id=lid))


@router.get("/{org_id}/users", response_model=list[dict])
def list_users(
    org_id: int,
    current_user: User = Depends(RoleRequired("owner", "admin")),
    db: Session = Depends(get_db)
):
    if current_user.organization_id != org_id:
        raise HTTPException(status_code=403, detail="Access denied")
    users = db.query(User).filter(User.organization_id == org_id).all()
    access = {}
    for a in db.query(UserLocationAccess).filter(UserLocationAccess.organization_id == org_id).all():
        access.setdefault(a.user_id, []).append(a.location_id)
    return [{
        "id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role.value,
        "is_active": u.is_active, "email_verified": bool(u.email_verified),
        "location_ids": sorted(access.get(u.id, [])), "created_at": u.created_at,
    } for u in users]


@router.post("/{org_id}/users")
def invite_user(
    org_id: int,
    req: UserInviteRequest,
    current_user: User = Depends(RoleRequired("owner", "admin")),
    db: Session = Depends(get_db)
):
    """Invite a teammate. They receive a one-time link (7 days) to set their own password."""
    from datetime import datetime, timedelta, timezone
    from app.config import settings
    from app.emailer import link, send_email
    from app.models.db_models import PasswordResetToken
    if current_user.organization_id != org_id:
        raise HTTPException(status_code=403, detail="Access denied")
    role = _parse_role(req.role)
    if role.value in PRIVILEGED_ROLES and current_user.role.value != "owner":
        raise HTTPException(status_code=403, detail="Only the account owner can invite owners or admins")
    email = req.email.strip().lower()
    if db.query(User).filter(func.lower(User.email) == email).first():
        raise HTTPException(status_code=400, detail="A user with this email already exists")

    user = User(organization_id=org_id, email=email, full_name=req.full_name, role=role, is_active=True,
                # Unusable random password: the invitee must set their own via the link
                password_hash=hash_password(secrets.token_urlsafe(32)))
    db.add(user)
    db.flush()
    _set_locations(db, org_id, user.id, req.location_ids)
    tok = secrets.token_urlsafe(32)
    db.add(PasswordResetToken(user_id=user.id, token=tok,
                              expires_at=datetime.now(timezone.utc) + timedelta(days=7)))
    db.add(AuditLog(organization_id=org_id, user_id=current_user.id, action="invite_user",
                    entity_type="User", entity_id=user.id))
    db.commit()
    org = db.query(Organization).filter(Organization.id == org_id).first()
    sent = send_email(email, f"You're invited to {org.name} on FoodFlow AI",
                      f"{current_user.full_name or 'A teammate'} invited you to FoodFlow AI.\n\n"
                      f"Set your password to get started (link valid 7 days):\n{link('/accept-invite?token=' + tok)}")
    out = {"id": user.id, "email": user.email, "full_name": user.full_name, "role": user.role.value,
           "location_ids": req.location_ids or [], "created_at": user.created_at, "email_sent": sent}
    if settings.ENVIRONMENT != "production":
        out["dev_invite_token"] = tok
    return out


@router.put("/{org_id}/users/{user_id}/role")
def update_user_role(
    org_id: int,
    user_id: int,
    new_role: str,
    current_user: User = Depends(RoleRequired("owner", "admin")),
    db: Session = Depends(get_db)
):
    if current_user.organization_id != org_id:
        raise HTTPException(status_code=403, detail="Access denied")
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot change your own role")
    user = db.query(User).filter(User.id == user_id, User.organization_id == org_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    role = _parse_role(new_role)
    if current_user.role.value != "owner" and (role.value in PRIVILEGED_ROLES or user.role.value in PRIVILEGED_ROLES):
        raise HTTPException(status_code=403, detail="Only the account owner can change owner or admin roles")
    user.role = role
    db.add(AuditLog(organization_id=org_id, user_id=current_user.id, action="update_user_role",
                    entity_type="User", entity_id=user_id, changes=role.value))
    db.commit()
    return {"message": "User role updated"}


class LocationAccessUpdate(BaseModel):
    location_ids: List[int]


@router.put("/{org_id}/users/{user_id}/locations")
def update_user_locations(
    org_id: int,
    user_id: int,
    req: LocationAccessUpdate,
    current_user: User = Depends(RoleRequired("owner", "admin")),
    db: Session = Depends(get_db),
):
    """Restrict a manager/staff user to specific locations. An empty list restores org-wide access."""
    if current_user.organization_id != org_id:
        raise HTTPException(status_code=403, detail="Access denied")
    user = db.query(User).filter(User.id == user_id, User.organization_id == org_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    _set_locations(db, org_id, user_id, req.location_ids)
    db.add(AuditLog(organization_id=org_id, user_id=current_user.id, action="update_user_locations",
                    entity_type="User", entity_id=user_id, changes=",".join(map(str, req.location_ids))))
    db.commit()
    return {"user_id": user_id, "location_ids": sorted(req.location_ids)}


@router.post("/{org_id}/users/{user_id}/deactivate")
def deactivate_user(
    org_id: int,
    user_id: int,
    current_user: User = Depends(RoleRequired("owner", "admin")),
    db: Session = Depends(get_db),
):
    from app.sessions import revoke_all
    if current_user.organization_id != org_id:
        raise HTTPException(status_code=403, detail="Access denied")
    user = db.query(User).filter(User.id == user_id, User.organization_id == org_id).first()
    if not user or user.id == current_user.id:
        raise HTTPException(status_code=404, detail="User not found")
    if user.role.value == "owner" and current_user.role.value != "owner":
        raise HTTPException(status_code=403, detail="Only the owner can deactivate an owner")
    user.is_active = False
    revoke_all(db, user)
    db.add(AuditLog(organization_id=org_id, user_id=current_user.id, action="deactivate_user",
                    entity_type="User", entity_id=user_id))
    db.commit()
    return {"message": "User deactivated"}


# ============================================================================
# ORGANIZATION UPDATE
# ============================================================================

@router.put("/me", response_model=OrganizationOut)
def update_my_organization(
    req: OrganizationUpdate,
    current_user: User = Depends(RoleRequired("owner", "admin")),
    db: Session = Depends(get_db),
):
    """Update current organization's profile."""
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    update_data = req.model_dump(exclude_none=True)
    for field, value in update_data.items():
        setattr(org, field, value)

    audit_log = AuditLog(
        organization_id=org.id,
        user_id=current_user.id,
        action="update_organization",
        entity_type="Organization",
        entity_id=org.id,
    )
    db.add(audit_log)
    db.commit()
    db.refresh(org)
    return org


# ============================================================================
# REGION MANAGEMENT
# ============================================================================

@router.post("/{org_id}/regions", response_model=RegionOut)
def create_region(
    org_id: int,
    req: RegionCreate,
    current_user: User = Depends(RoleRequired("owner", "admin")),
    db: Session = Depends(get_db),
):
    """Create a region (franchise area) for the organization."""
    if current_user.organization_id != org_id:
        raise HTTPException(status_code=403, detail="Access denied")

    region = Region(
        organization_id=org_id,
        name=req.name,
        description=req.description,
        manager_user_id=req.manager_user_id,
    )
    db.add(region)
    db.commit()
    db.refresh(region)
    return region


@router.get("/{org_id}/regions", response_model=list[RegionOut])
def list_regions(
    org_id: int,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    """List all regions for the organization."""
    if current_user.organization_id != org_id:
        raise HTTPException(status_code=403, detail="Access denied")

    return db.query(Region).filter(Region.organization_id == org_id).all()


@router.put("/{org_id}/regions/{region_id}", response_model=RegionOut)
def update_region(
    org_id: int,
    region_id: int,
    req: RegionCreate,
    current_user: User = Depends(RoleRequired("owner", "admin")),
    db: Session = Depends(get_db),
):
    """Update a region."""
    if current_user.organization_id != org_id:
        raise HTTPException(status_code=403, detail="Access denied")

    region = db.query(Region).filter(
        Region.id == region_id,
        Region.organization_id == org_id,
    ).first()

    if not region:
        raise HTTPException(status_code=404, detail="Region not found")

    region.name = req.name
    if req.description is not None:
        region.description = req.description
    if req.manager_user_id is not None:
        region.manager_user_id = req.manager_user_id

    db.commit()
    db.refresh(region)
    return region


@router.delete("/{org_id}/regions/{region_id}")
def delete_region(
    org_id: int,
    region_id: int,
    current_user: User = Depends(RoleRequired("owner", "admin")),
    db: Session = Depends(get_db),
):
    """Delete a region (un-assigns all locations from it)."""
    if current_user.organization_id != org_id:
        raise HTTPException(status_code=403, detail="Access denied")

    region = db.query(Region).filter(
        Region.id == region_id,
        Region.organization_id == org_id,
    ).first()

    if not region:
        raise HTTPException(status_code=404, detail="Region not found")

    # Un-assign locations
    db.query(Location).filter(Location.region_id == region_id).update({"region_id": None})
    db.delete(region)
    db.commit()

    return {"message": f"Region '{region.name}' deleted"}


# ============================================================================
# CONSOLIDATED DASHBOARD DATA
# ============================================================================

@router.get("/{org_id}/overview")
def org_overview(
    org_id: int,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    """
    Consolidated overview: location count, subscription status.
    Used by the corporate/franchise dashboard.
    """
    if current_user.organization_id != org_id:
        raise HTTPException(status_code=403, detail="Access denied")

    org = db.query(Organization).filter(Organization.id == org_id).first()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")

    locations = db.query(Location).filter(
        Location.organization_id == org_id,
        Location.is_active == True,
    ).all()

    regions = db.query(Region).filter(Region.organization_id == org_id).all()

    return {
        "organization_id": org.id,
        "name": org.name,
        "business_type": org.business_type,
        "country": getattr(org, "country", "US"),
        "active_location_count": len(locations),
        "region_count": len(regions),
        "locations": [
            {
                "id": loc.id,
                "name": loc.name,
                "city": getattr(loc, "city", None),
                "state": getattr(loc, "state", None),
                "timezone": getattr(loc, "timezone", "America/New_York"),
                "region_id": getattr(loc, "region_id", None),
            }
            for loc in locations
        ],
        "regions": [
            {"id": r.id, "name": r.name}
            for r in regions
        ],
    }
