"""
Waste scan (rules in app.waste_vision).
  GET  /waste-scan/status                 is the camera scan set up on this server
  POST /waste-scan?location_id=           photo -> suggested waste entries (nothing is saved; staff confirm)
Kitchen staff can scan. Limited to 10 scans a minute and 200 a day per address; the photo is not stored.
"""
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from app import waste_vision as wv
from app.access import get_location_or_404
from app.config import settings
from app.database import get_db
from app.middleware import CurrentUser, RoleRequired
from app.models.db_models import AuditLog, Ingredient, Menu, MenuItem, User

router = APIRouter(prefix="/waste-scan", tags=["waste scan"])
limiter = Limiter(key_func=get_remote_address)
TRANSPORT = None          # tests set an httpx.MockTransport here


@router.get("/status")
def status(current_user: User = Depends(CurrentUser())):
    return {"enabled": wv.enabled(), "model": settings.VISION_MODEL if wv.enabled() else None}


@router.post("")
@limiter.limit("10/minute;200/day")
async def scan(request: Request, location_id: int, file: UploadFile = File(...),
               current_user: User = Depends(RoleRequired("owner", "admin", "manager", "kitchen_staff")),
               db: Session = Depends(get_db)):
    if not wv.enabled():
        raise HTTPException(status_code=503, detail="Camera scan isn't set up on this server yet.")
    loc = get_location_or_404(db, current_user, location_id)
    data = await file.read(wv.MAX_IMAGE_BYTES + 1)
    if len(data) > wv.MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="The photo is too big (4 MB at most).")
    ctype = wv.sniff(data)
    if ctype is None:
        raise HTTPException(status_code=415, detail="Use a JPEG, PNG or WebP photo.")
    dishes = {}
    for m in db.query(MenuItem).join(Menu, Menu.id == MenuItem.menu_id).filter(
            Menu.organization_id == current_user.organization_id, Menu.location_id == loc.id).all():
        dishes.setdefault(m.id, {"id": m.id, "name": m.dish_name, "serving_size": m.serving_size})
    ingredients = {g.id: {"id": g.id, "name": g.name, "unit": g.unit} for g in db.query(Ingredient).filter(
        Ingredient.organization_id == current_user.organization_id).all()}
    if not dishes and not ingredients:
        raise HTTPException(status_code=409, detail="Add dishes or ingredients first, so the scan knows what to look for.")
    prompt = wv.build_prompt(list(dishes.values())[:150], list(ingredients.values())[:150])
    try:
        raw = wv.call_model(data, ctype, prompt, transport=TRANSPORT)
    except wv.VisionError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    out = wv.interpret(raw, dishes, ingredients)
    db.add(AuditLog(organization_id=current_user.organization_id, user_id=current_user.id, action="waste_scan",
                    entity_type="Location", entity_id=loc.id))
    db.commit()
    return out
