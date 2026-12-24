"""
Waste tracking — standalone waste entry and analytics.
Activates the WasteRecord model which previously was never populated.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import date, timedelta
from typing import Optional, List
from pydantic import BaseModel
from app.database import get_db
from app.models.db_models import WasteRecord, User, Location
from app.middleware import CurrentUser, RoleRequired

router = APIRouter(prefix="/waste", tags=["waste"])

WASTE_REASONS = [
    "overproduction",
    "spoilage",
    "expiration",
    "prep_error",
    "customer_return",
    "storage",
    "other",
]


def _scoped(db, user, location_id):
    from app.access import accessible_location_ids, get_location_or_404
    q = db.query(WasteRecord).filter(WasteRecord.organization_id == user.organization_id)
    if location_id:
        get_location_or_404(db, user, location_id)
        return q.filter(WasteRecord.location_id == location_id)
    allowed = accessible_location_ids(db, user)
    return q if allowed is None else q.filter(WasteRecord.location_id.in_(allowed))


class WasteEntryCreate(BaseModel):
    """Create a waste record."""
    location_id: int
    item_name: str
    item_type: str = "ingredient"      # "menu_item" | "ingredient"
    waste_lbs: float
    waste_cost: Optional[float] = None  # USD; calculated from unit_cost if omitted
    reason: str = "other"
    notes: Optional[str] = None
    waste_date: Optional[date] = None   # defaults to today


class WasteEntryOut(BaseModel):
    """Waste record response."""
    id: int
    organization_id: int
    location_id: int
    item_name: Optional[str] = None
    item_type: str
    waste_lbs: float
    waste_cost: Optional[float] = None
    reason: Optional[str] = None
    notes: Optional[str] = None
    waste_date: Optional[date] = None
    created_at: object

    class Config:
        from_attributes = True


@router.post("/", response_model=WasteEntryOut)
def create_waste_record(
    req: WasteEntryCreate,
    current_user: User = Depends(RoleRequired("owner", "admin", "manager", "kitchen_staff")),
    db: Session = Depends(get_db),
):
    """Record a waste event."""
    # Validate location belongs to org
    from app.access import get_location_or_404
    get_location_or_404(db, current_user, req.location_id)

    if req.reason not in WASTE_REASONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid reason. Must be one of: {', '.join(WASTE_REASONS)}"
        )

    record = WasteRecord(
        organization_id=current_user.organization_id,
        location_id=req.location_id,
        item_name=req.item_name,
        item_type=req.item_type,
        waste_lbs=req.waste_lbs,
        waste_cost=req.waste_cost,
        reason=req.reason,
        notes=req.notes,
        waste_date=req.waste_date or date.today(),
        recorded_by_user_id=current_user.id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.get("/", response_model=List[WasteEntryOut])
def list_waste_records(
    location_id: Optional[int] = None,
    days: int = 30,
    limit: int = 100,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    """List waste records for the organization."""
    start_date = date.today() - timedelta(days=days)
    query = _scoped(db, current_user, location_id).filter(WasteRecord.waste_date >= start_date)
    return query.order_by(WasteRecord.waste_date.desc()).limit(limit).all()


@router.get("/summary")
def waste_summary(
    location_id: Optional[int] = None,
    days: int = 30,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    """
    Waste summary: total lbs, total cost, breakdown by reason and item.
    """
    start_date = date.today() - timedelta(days=days)
    records = _scoped(db, current_user, location_id).filter(WasteRecord.waste_date >= start_date).all()

    if not records:
        return {
            "period_days": days,
            "total_records": 0,
            "total_waste_lbs": 0.0,
            "total_waste_cost_usd": 0.0,
            "by_reason": {},
            "by_item": [],
            "top_waste_items": [],
            "trend": "insufficient_data",
        }

    total_lbs = sum(r.waste_lbs or 0 for r in records)
    total_cost = sum(r.waste_cost or 0 for r in records)

    # By reason
    by_reason: dict = {}
    for r in records:
        reason = r.reason or "other"
        if reason not in by_reason:
            by_reason[reason] = {"count": 0, "waste_lbs": 0.0, "waste_cost_usd": 0.0}
        by_reason[reason]["count"] += 1
        by_reason[reason]["waste_lbs"] += r.waste_lbs or 0
        by_reason[reason]["waste_cost_usd"] += r.waste_cost or 0

    # By item
    by_item: dict = {}
    for r in records:
        item = r.item_name or "Unknown"
        if item not in by_item:
            by_item[item] = {"waste_lbs": 0.0, "waste_cost_usd": 0.0, "count": 0}
        by_item[item]["waste_lbs"] += r.waste_lbs or 0
        by_item[item]["waste_cost_usd"] += r.waste_cost or 0
        by_item[item]["count"] += 1

    top_waste_items = sorted(
        [{"item": k, **v} for k, v in by_item.items()],
        key=lambda x: x["waste_lbs"],
        reverse=True,
    )[:10]

    return {
        "period_days": days,
        "total_records": len(records),
        "total_waste_lbs": round(total_lbs, 2),
        "total_waste_cost_usd": round(total_cost, 2),
        "by_reason": {k: {
            "count": v["count"],
            "waste_lbs": round(v["waste_lbs"], 2),
            "waste_cost_usd": round(v["waste_cost_usd"], 2),
        } for k, v in by_reason.items()},
        "top_waste_items": top_waste_items,
        "trend": "tracked",
    }


@router.delete("/{record_id}")
def delete_waste_record(
    record_id: int,
    current_user: User = Depends(RoleRequired("owner", "admin", "manager")),
    db: Session = Depends(get_db),
):
    """Delete a waste record (e.g., entered in error)."""
    record = db.query(WasteRecord).filter(
        WasteRecord.id == record_id,
        WasteRecord.organization_id == current_user.organization_id,
    ).first()
    if not record:
        raise HTTPException(status_code=404, detail="Waste record not found")
    db.delete(record)
    db.commit()
    return {"message": "Waste record deleted"}
