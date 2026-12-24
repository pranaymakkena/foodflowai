"""
Dish photos for Kitchen mode and the guest QR form.
  PUT    /menu/items/{id}/photo     upload (owner, admin, manager): one JPEG, PNG or WebP up to 300 KB
  DELETE /menu/items/{id}/photo
  GET    /menu/photos/{token}       the picture (no login, so <img> tags work; the token is random and changes with
                                    each new photo, so it is cached for a year)
The app shrinks photos on the phone (longest side 480 px) before uploading, so the size limit is rarely reached.
"""
import secrets

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy.orm import Session, undefer

from app.database import get_db
from app.middleware import RoleRequired
from app.models.db_models import AuditLog, Menu, MenuItem, User

router = APIRouter(prefix="/menu", tags=["dish photos"])
MAX_BYTES = 300 * 1024
MAGIC = {"image/jpeg": (b"\xff\xd8\xff",), "image/png": (b"\x89PNG\r\n\x1a\n",), "image/webp": (b"RIFF",)}


def _sniff(data: bytes):
    for ctype, prefixes in MAGIC.items():
        if any(data.startswith(p) for p in prefixes):
            if ctype == "image/webp" and data[8:12] != b"WEBP":
                continue
            return ctype
    return None


def _item(db: Session, user: User, item_id: int) -> MenuItem:
    item = db.query(MenuItem).join(Menu, Menu.id == MenuItem.menu_id).filter(
        MenuItem.id == item_id, Menu.organization_id == user.organization_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Dish not found")
    return item


@router.put("/items/{item_id}/photo")
async def upload_photo(item_id: int, file: UploadFile = File(...),
                       current_user: User = Depends(RoleRequired("owner", "admin", "manager")),
                       db: Session = Depends(get_db)):
    item = _item(db, current_user, item_id)
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="The photo is too big (300 KB at most).")
    ctype = _sniff(data)
    if ctype is None:
        raise HTTPException(status_code=415, detail="Use a JPEG, PNG or WebP photo.")
    item.photo, item.photo_type, item.photo_token = data, ctype, secrets.token_urlsafe(12)
    db.add(AuditLog(organization_id=current_user.organization_id, user_id=current_user.id, action="dish_photo_set",
                    entity_type="MenuItem", entity_id=item.id))
    db.commit()
    return {"id": item.id, "photo_url": item.photo_url}


@router.delete("/items/{item_id}/photo")
def delete_photo(item_id: int, current_user: User = Depends(RoleRequired("owner", "admin", "manager")),
                 db: Session = Depends(get_db)):
    item = _item(db, current_user, item_id)
    item.photo = item.photo_type = item.photo_token = None
    db.commit()
    return {"id": item.id, "photo_url": None}


@router.get("/photos/{token}")
def get_photo(token: str, db: Session = Depends(get_db)):
    item = None
    if 8 <= len(token) <= 64:
        item = db.query(MenuItem).options(undefer(MenuItem.photo)).filter(MenuItem.photo_token == token).first()
    if item is None or not item.photo:
        raise HTTPException(status_code=404, detail="Photo not found")
    return Response(content=item.photo, media_type=item.photo_type or "image/jpeg",
                    headers={"Cache-Control": "public, max-age=31536000, immutable",
                             "Content-Security-Policy": "default-src 'none'", "Cross-Origin-Resource-Policy": "cross-origin"})
