"""
Customer data controls (export, deletion, retention).

These support requests under US state privacy laws (e.g. CCPA/CPRA) and customer
contracts. They are tools, not a compliance certification.

  GET  /privacy/export            owner: full JSON export of the organization's data
  PUT  /privacy/retention         owner: set how long operational records are kept
  POST /privacy/retention/apply   owner: purge records older than the retention window now
  POST /privacy/delete-account    owner: permanently delete the organization and all its data
"""
import json
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Session

from app import storage
from app.auth import verify_password
from app.database import get_db
from app.middleware import RoleRequired
from app.models import db_models as m

router = APIRouter(prefix="/privacy", tags=["privacy"])

# Never exported
SECRET_COLUMNS = {"password_hash", "token_hash", "token", "api_key", "api_secret", "refresh_token_enc"}

# Deletion order: children before parents
ORG_TABLES = [
    m.LocalEvent, m.StaffMember, m.PurchaseOrderLine, m.PurchaseOrder, m.SupplierPrice, m.Supplier, m.ForecastFeedback, m.StoreClosure, m.GuestFeedback, m.IntradayVelocityAlert, m.DemandOverride, m.DemandImputation, m.ItemSaleHourly, m.LocationWeatherDaily,
    m.SquareOrder, m.PosWebhookEvent, m.ForecastJob,
    m.ItemForecast, m.ForecastRun, m.PrepTask, m.ItemSale, m.StockMovement, m.RoiBaseline, m.WasteRecord,
    m.Feedback, m.Prediction, m.MealLog, m.Inventory, m.ImportJob, m.UserLocationAccess,
    m.Payment, m.Subscription, m.AuditLog, m.Lead,
]
RETENTION_TABLES = [(m.ItemSale, "sale_date"), (m.MealLog, "date"), (m.WasteRecord, "waste_date"),
                    (m.StockMovement, "movement_date"), (m.ItemForecast, "forecast_date"),
                    (m.PrepTask, "prep_date"), (m.IntradayVelocityAlert, "alert_date"),
                    (m.DemandOverride, "end_date"), (m.DemandImputation, "sale_date"),
                    (m.ItemSaleHourly, "sale_date"), (m.LocationWeatherDaily, "date"), (m.SquareOrder, "created_at"),
                    (m.PosWebhookEvent, "received_at"), (m.AuditLog, "created_at"),
                    (m.GuestFeedback, "visit_date"), (m.ForecastFeedback, "forecast_date"),
                    (m.StoreClosure, "end_date"), (m.LocalEvent, "end_date")]


def _row(obj) -> dict:
    out = {}
    for c in sa_inspect(obj).mapper.column_attrs:
        if c.key in SECRET_COLUMNS:
            continue
        v = getattr(obj, c.key)
        if isinstance(v, (bytes, bytearray, memoryview)):     # e.g. dish photos: not part of the JSON export
            continue
        out[c.key] = v.isoformat() if isinstance(v, (date, datetime)) else (v.value if hasattr(v, "value") else v)
    return out


def _org_menu_item_ids(db, org_id):
    return [i.id for i in db.query(m.MenuItem.id).join(m.Menu, m.Menu.id == m.MenuItem.menu_id)
            .filter(m.Menu.organization_id == org_id)]


@router.get("/export")
def export(current_user: m.User = Depends(RoleRequired("owner")), db: Session = Depends(get_db)):
    org_id = current_user.organization_id
    data = {"exported_at": datetime.now(timezone.utc).isoformat(),
            "organization": _row(db.query(m.Organization).get(org_id))}
    for model in ORG_TABLES + [m.Location, m.Region, m.Menu, m.Ingredient, m.User]:
        data[model.__tablename__] = [_row(r) for r in db.query(model).filter(model.organization_id == org_id)]
    item_ids = _org_menu_item_ids(db, org_id)
    data["menu_items"] = [_row(r) for r in db.query(m.MenuItem).filter(m.MenuItem.id.in_(item_ids))] if item_ids else []
    data["recipes"] = [_row(r) for r in db.query(m.Recipe).filter(m.Recipe.menu_item_id.in_(item_ids))] if item_ids else []
    db.add(m.AuditLog(organization_id=org_id, user_id=current_user.id, action="data_export"))
    db.commit()
    return Response(json.dumps(data, default=str, indent=1), media_type="application/json",
                    headers={"Content-Disposition": f"attachment; filename=foodsavo_export_org{org_id}.json"})


class RetentionIn(BaseModel):
    days: Optional[int] = Field(default=None, ge=90, le=3650)   # None = keep indefinitely


@router.put("/retention")
def set_retention(req: RetentionIn, current_user: m.User = Depends(RoleRequired("owner")), db: Session = Depends(get_db)):
    org = db.query(m.Organization).get(current_user.organization_id)
    org.data_retention_days = req.days
    db.add(m.AuditLog(organization_id=org.id, user_id=current_user.id, action="set_retention", changes=str(req.days)))
    db.commit()
    return {"data_retention_days": org.data_retention_days}


def apply_retention(db: Session, org_id: int) -> dict:
    org = db.query(m.Organization).get(org_id)
    if not org or not org.data_retention_days:
        return {}
    cutoff = date.today() - timedelta(days=org.data_retention_days)
    out = {}
    for model, col in RETENTION_TABLES:
        column = getattr(model, col)
        value = datetime.combine(cutoff, datetime.min.time(), tzinfo=timezone.utc) if col == "created_at" else cutoff
        out[model.__tablename__] = db.query(model).filter(model.organization_id == org_id, column < value) \
            .delete(synchronize_session=False)
    return out


@router.post("/retention/apply")
def run_retention(current_user: m.User = Depends(RoleRequired("owner")), db: Session = Depends(get_db)):
    deleted = apply_retention(db, current_user.organization_id)
    if not deleted:
        raise HTTPException(status_code=400, detail="Set a retention period first.")
    db.commit()
    return {"deleted": deleted}


class DeleteAccountIn(BaseModel):
    password: str
    confirm_business_name: str


@router.post("/delete-account")
def delete_account(req: DeleteAccountIn, current_user: m.User = Depends(RoleRequired("owner")),
                   db: Session = Depends(get_db)):
    org_id = current_user.organization_id
    org = db.query(m.Organization).get(org_id)
    if not verify_password(req.password, current_user.password_hash):
        raise HTTPException(status_code=403, detail="Password is incorrect")
    if req.confirm_business_name.strip() != (org.name or "").strip():
        raise HTTPException(status_code=400, detail="Type your business name exactly to confirm")

    item_ids = _org_menu_item_ids(db, org_id)
    for model in ORG_TABLES:  # item_sales reference menu_items, so these go first
        db.query(model).filter(model.organization_id == org_id).delete(synchronize_session=False)
    if item_ids:
        db.query(m.Recipe).filter(m.Recipe.menu_item_id.in_(item_ids)).delete(synchronize_session=False)
        db.query(m.MenuItem).filter(m.MenuItem.id.in_(item_ids)).delete(synchronize_session=False)
    db.query(m.Menu).filter(m.Menu.organization_id == org_id).delete(synchronize_session=False)
    db.query(m.Ingredient).filter(m.Ingredient.organization_id == org_id).delete(synchronize_session=False)
    user_ids = [u.id for u in db.query(m.User.id).filter(m.User.organization_id == org_id)]
    for model in (m.RefreshToken, m.PasswordResetToken, m.EmailVerificationToken, m.IdempotencyRecord):
        db.query(model).filter(model.user_id.in_(user_ids)).delete(synchronize_session=False)
    db.query(m.Location).filter(m.Location.organization_id == org_id).update({"region_id": None})
    db.query(m.Location).filter(m.Location.organization_id == org_id).delete(synchronize_session=False)
    db.query(m.Region).filter(m.Region.organization_id == org_id).delete(synchronize_session=False)
    db.query(m.User).filter(m.User.organization_id == org_id).delete(synchronize_session=False)
    db.query(m.Organization).filter(m.Organization.id == org_id).delete(synchronize_session=False)
    db.commit()
    files = sum(storage.delete_prefix(p) for p in (
        f"uploads/sales/org-{org_id}/", f"uploads/inventory/org-{org_id}/",
        f"imports/pending/org-{org_id}/", f"models/org-{org_id}/"))
    return {"message": "Your organization and all of its data have been deleted.", "files_deleted": files}
