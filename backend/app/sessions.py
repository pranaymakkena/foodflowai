"""
Session tokens.

Access token: short-lived JWT carrying user id, org, role and token_version ("tv").
Refresh token: random opaque string, stored as SHA-256 hash, rotated on every use.
Revocation: bump users.token_version (invalidates every access token at once) and
mark refresh tokens revoked.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.auth import create_access_token
from app.config import settings
from app.models.db_models import RefreshToken, User


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _now():
    return datetime.now(timezone.utc)


def _aware(dt):
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def issue_tokens(db: Session, user: User) -> dict:
    access = create_access_token(
        data={"sub": user.id, "org_id": user.organization_id, "role": user.role.value,
              "tv": user.token_version or 0, "type": "access"},
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_MINUTES),
    )
    raw = secrets.token_urlsafe(48)
    db.add(RefreshToken(user_id=user.id, token_hash=_hash(raw),
                        expires_at=_now() + timedelta(days=settings.REFRESH_TOKEN_DAYS)))
    db.flush()
    return {"access_token": access, "refresh_token": raw, "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_MINUTES * 60}


def rotate_refresh(db: Session, raw: str):
    """Returns (user, new_tokens) or (None, None). Reuse of a revoked token revokes the whole family."""
    row = db.query(RefreshToken).filter(RefreshToken.token_hash == _hash(raw)).first()
    if not row:
        return None, None
    user = db.query(User).filter(User.id == row.user_id).first()
    if row.revoked_at is not None:
        # A revoked token being replayed suggests theft: kill every session for this user.
        if user:
            revoke_all(db, user)
            db.commit()
        return None, None
    if _aware(row.expires_at) < _now() or not user or not user.is_active:
        return None, None
    row.revoked_at = _now()
    tokens = issue_tokens(db, user)
    db.commit()
    return user, tokens


def revoke_refresh(db: Session, raw: str, user_id: int) -> None:
    row = db.query(RefreshToken).filter(RefreshToken.token_hash == _hash(raw),
                                        RefreshToken.user_id == user_id).first()
    if row and row.revoked_at is None:
        row.revoked_at = _now()


def revoke_all(db: Session, user: User) -> None:
    user.token_version = (user.token_version or 0) + 1
    db.query(RefreshToken).filter(RefreshToken.user_id == user.id,
                                  RefreshToken.revoked_at.is_(None)).update(
        {"revoked_at": _now()}, synchronize_session=False)
