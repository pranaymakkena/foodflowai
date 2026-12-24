"""
Import job tracking — shows history of CSV uploads and POS syncs.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel
from app.database import get_db
from app.models.db_models import ImportJob, ImportJobStatus, User
from app.middleware import CurrentUser

router = APIRouter(prefix="/imports", tags=["imports"])


class ImportJobOut(BaseModel):
    id: int
    organization_id: int
    location_id: Optional[int] = None
    source: str
    original_filename: Optional[str] = None
    status: str
    rows_total: int
    rows_imported: int
    rows_skipped: int
    rows_failed: int
    error_log: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


@router.get("/", response_model=List[ImportJobOut])
def list_import_jobs(
    location_id: Optional[int] = None,
    source: Optional[str] = None,
    limit: int = 50,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    """List import and sync history for the organization."""
    query = db.query(ImportJob).filter(
        ImportJob.organization_id == current_user.organization_id
    )
    if location_id:
        query = query.filter(ImportJob.location_id == location_id)
    if source:
        query = query.filter(ImportJob.source == source)

    return query.order_by(ImportJob.created_at.desc()).limit(limit).all()


@router.get("/{job_id}", response_model=ImportJobOut)
def get_import_job(
    job_id: int,
    current_user: User = Depends(CurrentUser()),
    db: Session = Depends(get_db),
):
    """Get a specific import job's details."""
    from fastapi import HTTPException
    job = db.query(ImportJob).filter(
        ImportJob.id == job_id,
        ImportJob.organization_id == current_user.organization_id,
    ).first()
    if not job:
        raise HTTPException(status_code=404, detail="Import job not found")
    return job
