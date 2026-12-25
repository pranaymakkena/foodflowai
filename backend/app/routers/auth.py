"""
Authentication: signup, login, refresh, logout, email verification, password reset,
invitation acceptance.

Tokens: short-lived access JWT + rotating refresh token (app.sessions).
Email links: sent via app.emailer. Outside production the token is also returned
in the response so the flow can be completed without an email provider.
"""
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.auth import hash_password, verify_password
from app.config import settings
from app.database import get_db
from app.emailer import link, send_email
from app.markets import market_code
from app.middleware import CurrentUser
from app.models.db_models import (
    AuditLog, EmailVerificationToken, Location, Organization, PasswordResetToken, Subscription,
    SubscriptionStatus, User, UserRole,
)
from app.schemas.auth import ChangePasswordRequest, LoginRequest, LoginResponse, SignupRequest, SignupResponse
from app.sessions import issue_tokens, revoke_all, revoke_refresh, rotate_refresh

router = APIRouter(prefix="/auth", tags=["auth"])
limiter = Limiter(key_func=get_remote_address)
logger = logging.getLogger("uvicorn.error")

DUMMY_HASH = "$2b$12$90QAGCEM6l1odsNvPgwXjuyIETBdlvWSA7T60gyRgQC.JwQyj./ym"


def _now():
    return datetime.now(timezone.utc)


def _aware(dt):
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _dev(payload: dict, **extra) -> dict:
    """Expose one-time tokens only outside production (for local testing without email)."""
    if settings.ENVIRONMENT != "production":
        payload.update(extra)
    return payload


def _check_password_strength(pw: str) -> None:
    if len(pw) < 8 or len(pw) > 128:
        raise HTTPException(status_code=400, detail="Password must be 8–128 characters")
    if not re.search(r"[A-Z]", pw) or not re.search(r"[0-9]", pw):
        raise HTTPException(status_code=400, detail="Password needs at least one uppercase letter and one digit")


def _audit(db, user, action):
    db.add(AuditLog(organization_id=user.organization_id, user_id=user.id, action=action,
                    entity_type="User", entity_id=user.id))


def _send_verification(db: Session, user: User) -> str:
    db.query(EmailVerificationToken).filter(EmailVerificationToken.user_id == user.id,
                                            EmailVerificationToken.verified_at.is_(None)).delete()
    tok = secrets.token_urlsafe(32)
    db.add(EmailVerificationToken(user_id=user.id, token=tok, expires_at=_now() + timedelta(hours=24)))
    send_email(user.email, "Confirm your FoodFlow AI email",
               f"Hi {user.full_name or ''},\n\nConfirm your email address:\n{link('/verify-email?token=' + tok)}\n\n"
               "This link expires in 24 hours.")
    return tok


def _market_fields(user: User) -> dict:
    from sqlalchemy.orm import object_session
    from app.markets import market_info, org_market
    code = org_market(object_session(user), user.organization_id)
    return {"market": code, "currency": market_info(code)["currency"]}


def _session_extras(user: User) -> dict:
    """Sent with login/signup so the app can open the right page and show the profile without extra requests."""
    from sqlalchemy.orm import object_session
    first = object_session(user).query(Location.id).filter(Location.organization_id == user.organization_id) \
        .order_by(Location.id).first()
    return {"has_locations": first is not None, "first_location_id": first[0] if first else None,
            "is_platform_admin": user.email.lower() in settings.platform_admin_emails}


def _login_payload(user: User, tokens: dict, **extra) -> dict:
    return {"user_id": user.id, "email": user.email, "full_name": user.full_name,
            "organization_id": user.organization_id, "role": user.role,
            "email_verified": bool(user.email_verified), **_market_fields(user), **_session_extras(user),
            "language": user.language, **tokens, **extra}


# ---------------------------------------------------------------------------
# Signup / login / sessions
# ---------------------------------------------------------------------------

@router.post("/signup", response_model=SignupResponse)
@limiter.limit("10/minute")
def signup(req: SignupRequest, request: Request, db: Session = Depends(get_db)):
    """Create the user, their organization and a 14-day free trial."""
    email = req.email.strip().lower()
    if db.query(User).filter(func.lower(User.email) == email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    org = Organization(name=req.business_name, business_type=req.business_type, email=email,
                       country=market_code(req.country), stated_location_count=max(1, req.location_count or 1))
    db.add(org)
    db.flush()
    user = User(organization_id=org.id, email=email, password_hash=hash_password(req.password),
                full_name=req.full_name, role=UserRole.OWNER, is_active=True, email_verified=False)
    db.add(user)
    db.flush()
    db.add(Subscription(organization_id=org.id, status=SubscriptionStatus.TRIAL, plan_code="growth",
                        trial_end_date=_now() + timedelta(days=settings.TRIAL_DAYS), quantity=1))
    _audit(db, user, "signup")
    verify_token = _send_verification(db, user)
    tokens = issue_tokens(db, user)
    db.commit()
    return SignupResponse(**_dev(_login_payload(user, tokens), dev_verification_token=verify_token))


@router.post("/login", response_model=None)
@limiter.limit("10/minute")
def login(req: LoginRequest, request: Request, db: Session = Depends(get_db)):
    email = req.email.strip().lower()
    user = db.query(User).filter(func.lower(User.email) == email).first()
    if not user:
        verify_password(req.password, DUMMY_HASH)  # equalize timing to prevent user enumeration
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="User account is inactive")
    if user.totp_enabled:
        # Password is right; the session starts only after the code from the authenticator app (POST /auth/login/mfa)
        from datetime import timedelta as _td
        from app.auth import create_access_token
        return {"mfa_required": True, "expires_in": 300,
                "mfa_token": create_access_token({"sub": user.id, "type": "mfa", "tv": int(user.token_version or 0)}, _td(minutes=5))}
    user.last_login = _now()
    _audit(db, user, "login")
    tokens = issue_tokens(db, user)
    db.commit()
    return LoginResponse(**_login_payload(user, tokens))


class RefreshRequest(BaseModel):
    refresh_token: str


@router.post("/refresh")
@limiter.limit("30/minute")
def refresh(req: RefreshRequest, request: Request, db: Session = Depends(get_db)):
    user, tokens = rotate_refresh(db, req.refresh_token)
    if not user:
        raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")
    return tokens


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None


@router.post("/logout")
def logout(req: Optional[LogoutRequest] = None, current_user: User = Depends(CurrentUser()),
           db: Session = Depends(get_db)):
    if req and req.refresh_token:
        revoke_refresh(db, req.refresh_token, current_user.id)
    _audit(db, current_user, "logout")
    db.commit()
    return {"message": "Logged out successfully"}


@router.post("/logout-all")
def logout_all(current_user: User = Depends(CurrentUser()), db: Session = Depends(get_db)):
    """Revoke every session for this user on every device."""
    revoke_all(db, current_user)
    _audit(db, current_user, "logout_all")
    db.commit()
    return {"message": "Signed out on all devices"}


@router.get("/me")
def get_current_user(current_user: User = Depends(CurrentUser())):
    return {
        "user_id": current_user.id, "email": current_user.email, "full_name": current_user.full_name,
        "organization_id": current_user.organization_id, "role": current_user.role.value,
        "email_verified": bool(current_user.email_verified),
        **_market_fields(current_user),
        "is_platform_admin": current_user.email.lower() in settings.platform_admin_emails,
        "language": current_user.language, "mfa_enabled": bool(current_user.totp_enabled),
    }


APP_LANGUAGES = ("en", "hi", "te", "es")


class LanguageIn(BaseModel):
    language: str


@router.put("/me/language")
def set_language(req: LanguageIn, current_user: User = Depends(CurrentUser()), db: Session = Depends(get_db)):
    """Save the signed-in user's app language, so it follows them to every device."""
    lang = (req.language or "").strip().lower()
    if lang not in APP_LANGUAGES:
        raise HTTPException(status_code=400, detail=f"language must be one of {list(APP_LANGUAGES)}")
    current_user.language = lang
    db.commit()
    return {"language": lang}


# ---------------------------------------------------------------------------
# Email verification
# ---------------------------------------------------------------------------

class TokenRequest(BaseModel):
    token: str


@router.post("/send-verification")
@limiter.limit("5/minute")
def send_verification(request: Request, current_user: User = Depends(CurrentUser()), db: Session = Depends(get_db)):
    if current_user.email_verified:
        return {"message": "Email already verified"}
    tok = _send_verification(db, current_user)
    db.commit()
    return _dev({"message": "Verification email sent"}, dev_token=tok)


@router.post("/verify-email")
@limiter.limit("10/minute")
def verify_email(req: TokenRequest, request: Request, db: Session = Depends(get_db)):
    row = db.query(EmailVerificationToken).filter(EmailVerificationToken.token == req.token,
                                                  EmailVerificationToken.verified_at.is_(None)).first()
    if not row or _aware(row.expires_at) < _now():
        raise HTTPException(status_code=400, detail="This verification link is invalid or has expired.")
    user = db.query(User).filter(User.id == row.user_id).first()
    user.email_verified = True
    row.verified_at = _now()
    _audit(db, user, "verify_email")
    db.commit()
    return {"message": "Email verified"}


# ---------------------------------------------------------------------------
# Password reset / change / invitation acceptance
# ---------------------------------------------------------------------------

class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


@router.post("/forgot-password")
@limiter.limit("5/minute")
def forgot_password(req: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    """Always returns the same message so it can't be used to discover registered emails."""
    generic = {"message": "If that email is registered, password reset instructions have been sent."}
    user = db.query(User).filter(func.lower(User.email) == req.email.strip().lower()).first()
    if not user:
        return generic
    db.query(PasswordResetToken).filter(PasswordResetToken.user_id == user.id,
                                        PasswordResetToken.used_at.is_(None)).delete()
    tok = secrets.token_urlsafe(32)
    db.add(PasswordResetToken(user_id=user.id, token=tok, expires_at=_now() + timedelta(hours=1)))
    db.commit()
    send_email(user.email, "Reset your FoodFlow AI password",
               f"Reset your password here (valid for 1 hour):\n{link('/reset-password?token=' + tok)}\n\n"
               "If you didn't ask for this, you can ignore this email.")
    return _dev(dict(generic), dev_token=tok)


def _consume_reset_token(db: Session, token: str) -> User:
    row = db.query(PasswordResetToken).filter(PasswordResetToken.token == token,
                                              PasswordResetToken.used_at.is_(None)).first()
    if not row or _aware(row.expires_at) < _now():
        raise HTTPException(status_code=400, detail="This link is invalid or has expired. Request a new one.")
    user = db.query(User).filter(User.id == row.user_id).first()
    if not user:
        raise HTTPException(status_code=400, detail="This link is invalid or has expired.")
    row.used_at = _now()
    return user


@router.post("/reset-password")
@limiter.limit("10/minute")
def reset_password(req: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    _check_password_strength(req.new_password)
    user = _consume_reset_token(db, req.token)
    user.password_hash = hash_password(req.new_password)
    user.email_verified = True  # they proved control of the inbox
    revoke_all(db, user)
    _audit(db, user, "password_reset")
    db.commit()
    return {"message": "Password reset successfully. You can now log in with your new password."}


@router.post("/accept-invite")
@limiter.limit("10/minute")
def accept_invite(req: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    """Invited users set their own password with the token from their invitation email."""
    _check_password_strength(req.new_password)
    user = _consume_reset_token(db, req.token)
    user.password_hash = hash_password(req.new_password)
    user.email_verified = True
    user.is_active = True
    revoke_all(db, user)
    _audit(db, user, "accept_invite")
    tokens = issue_tokens(db, user)
    db.commit()
    return _login_payload(user, tokens)


@router.post("/change-password")
def change_password(req: ChangePasswordRequest, current_user: User = Depends(CurrentUser()),
                    db: Session = Depends(get_db)):
    if not verify_password(req.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    current_user.password_hash = hash_password(req.new_password)
    revoke_all(db, current_user)  # other devices must sign in again
    _audit(db, current_user, "change_password")
    tokens = issue_tokens(db, current_user)
    db.commit()
    return {"message": "Password changed successfully", **tokens}
