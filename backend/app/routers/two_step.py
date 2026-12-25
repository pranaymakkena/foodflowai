"""
Two-step login with an authenticator app (rules in app.mfa).
  GET  /auth/mfa/status                    is it on, and how many recovery codes are left
  POST /auth/mfa/setup        {password}   start: returns the secret and a QR code to scan (not on yet)
  POST /auth/mfa/enable       {code}       finish: checks the first code, turns it on, returns 10 recovery codes (shown once)
  POST /auth/mfa/disable      {password, code}   turn it off
  POST /auth/mfa/recovery-codes {password, code} make 10 new recovery codes (the old ones stop working)
  POST /auth/login/mfa        {mfa_token, code}  second step of signing in; `code` is the 6-digit code or a recovery code
The password step of POST /auth/login answers {mfa_required, mfa_token} instead of a session when it is on.
Wrong codes: 5 in a row lock the second step for 15 minutes. Each use of a code or recovery code is audit-logged, and
the owner of the account is emailed when a recovery code is used or two-step login is turned off.
Wrong codes in signed-in actions answer 400 (not 401, which the app reads as "your session expired").
"""
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import mfa
from app.auth import decode_token, verify_password
from app.database import get_db
from app.emailer import send_email
from app.middleware import CurrentUser
from app.models.db_models import AuditLog, User
from app.routers.auth import _aware, _audit, _login_payload, _now, limiter
from app.schemas.auth import LoginResponse
from app.sessions import issue_tokens

router = APIRouter(prefix="/auth", tags=["two-step login"])


def check_code(db: Session, user: User, code: str, fail_status: int = 400, allow_recovery: bool = True) -> str:
    """
    Accepts a current authenticator code or an unused recovery code. Returns "totp" or "recovery".
    Wrong codes are counted and saved before the error is raised; five in a row lock it for 15 minutes.
    """
    now = _now()
    if user.mfa_locked_until and _aware(user.mfa_locked_until) > now:
        mins = max(1, int((_aware(user.mfa_locked_until) - now).total_seconds() // 60) + 1)
        raise HTTPException(status_code=429, detail=f"Too many wrong codes. Try again in {mins} minute(s).")
    secret = mfa.decrypt_secret(user.totp_secret_enc)
    how = None
    if secret:
        step = mfa.verify_totp(secret, code, user.totp_last_step or 0)
        if step is not None:
            user.totp_last_step, how = step, "totp"
    if how is None and allow_recovery and user.totp_enabled:
        left = mfa.use_recovery_code(user.recovery_codes, code)
        if left is not None:
            user.recovery_codes, how = left, "recovery"
    if how:
        user.mfa_failed_count, user.mfa_locked_until = 0, None
        return how
    user.mfa_failed_count = (user.mfa_failed_count or 0) + 1
    if user.mfa_failed_count >= mfa.MAX_FAILURES:
        user.mfa_failed_count = 0
        user.mfa_locked_until = now + timedelta(minutes=mfa.LOCK_MINUTES)
        _audit(db, user, "mfa_locked")
    db.commit()                                   # the count must survive the error below
    raise HTTPException(status_code=fail_status, detail="That code isn't right. Check the code in your authenticator app and try again.")


def _need_password(user: User, password: str) -> None:
    if not verify_password(password, user.password_hash):
        raise HTTPException(status_code=400, detail="Your password isn't right.")


@router.get("/mfa/status")
def mfa_status(current_user: User = Depends(CurrentUser())):
    return {"enabled": bool(current_user.totp_enabled), "recovery_codes_left": mfa.recovery_left(current_user.recovery_codes)
            if current_user.totp_enabled else 0}


class PasswordIn(BaseModel):
    password: str = Field(max_length=128)


@router.post("/mfa/setup")
@limiter.limit("10/minute")
def mfa_setup(req: PasswordIn, request: Request, current_user: User = Depends(CurrentUser()), db: Session = Depends(get_db)):
    if current_user.totp_enabled:
        raise HTTPException(status_code=409, detail="Two-step login is already on.")
    _need_password(current_user, req.password)
    secret = mfa.new_secret()
    current_user.totp_secret_enc = mfa.encrypt_secret(secret)
    current_user.totp_last_step = 0
    db.commit()
    uri = mfa.otpauth_uri(secret, current_user.email)
    return {"secret": " ".join(secret[i:i + 4] for i in range(0, len(secret), 4)), "otpauth_uri": uri, "qr_svg": mfa.qr_svg(uri)}


class CodeIn(BaseModel):
    code: str = Field(max_length=32)


@router.post("/mfa/enable")
@limiter.limit("10/minute")
def mfa_enable(req: CodeIn, request: Request, current_user: User = Depends(CurrentUser()), db: Session = Depends(get_db)):
    if current_user.totp_enabled:
        raise HTTPException(status_code=409, detail="Two-step login is already on.")
    if not current_user.totp_secret_enc:
        raise HTTPException(status_code=409, detail="Start setup first.")
    check_code(db, current_user, req.code, allow_recovery=False)
    shown, stored = mfa.new_recovery_codes()
    current_user.totp_enabled, current_user.recovery_codes = True, stored
    _audit(db, current_user, "mfa_enabled")
    db.commit()
    return {"enabled": True, "recovery_codes": shown}


class PasswordCodeIn(BaseModel):
    password: str = Field(max_length=128)
    code: str = Field(max_length=32)


@router.post("/mfa/disable")
@limiter.limit("10/minute")
def mfa_disable(req: PasswordCodeIn, request: Request, current_user: User = Depends(CurrentUser()), db: Session = Depends(get_db)):
    if not current_user.totp_enabled:
        raise HTTPException(status_code=409, detail="Two-step login isn't on.")
    _need_password(current_user, req.password)
    check_code(db, current_user, req.code)
    current_user.totp_enabled, current_user.totp_secret_enc, current_user.recovery_codes = False, None, None
    current_user.totp_last_step = 0
    _audit(db, current_user, "mfa_disabled")
    db.commit()
    send_email(current_user.email, "Two-step login was turned off on your FoodFlow AI account",
               "Two-step login was just turned off on your account. If this wasn't you, change your password now.")
    return {"enabled": False}


@router.post("/mfa/recovery-codes")
@limiter.limit("10/minute")
def mfa_new_recovery_codes(req: PasswordCodeIn, request: Request, current_user: User = Depends(CurrentUser()),
                           db: Session = Depends(get_db)):
    if not current_user.totp_enabled:
        raise HTTPException(status_code=409, detail="Two-step login isn't on.")
    _need_password(current_user, req.password)
    check_code(db, current_user, req.code)
    shown, stored = mfa.new_recovery_codes()
    current_user.recovery_codes = stored
    _audit(db, current_user, "mfa_recovery_codes_renewed")
    db.commit()
    return {"recovery_codes": shown}


class MfaLoginIn(BaseModel):
    mfa_token: str = Field(max_length=2000)
    code: str = Field(max_length=32)


@router.post("/login/mfa", response_model=LoginResponse)
@limiter.limit("10/minute")
def login_mfa(req: MfaLoginIn, request: Request, db: Session = Depends(get_db)):
    payload = decode_token(req.mfa_token)
    if not payload or payload.get("type") != "mfa":
        raise HTTPException(status_code=401, detail="Your sign-in timed out. Enter your password again.")
    try:
        user = db.query(User).filter(User.id == int(payload["sub"])).first()
    except (KeyError, ValueError, TypeError):
        user = None
    if user is None or not user.is_active or not user.totp_enabled or int(payload.get("tv", 0)) != int(user.token_version or 0):
        raise HTTPException(status_code=401, detail="Your sign-in timed out. Enter your password again.")
    how = check_code(db, user, req.code, fail_status=401)
    user.last_login = _now()
    _audit(db, user, "login" if how == "totp" else "login_recovery_code")
    tokens = issue_tokens(db, user)
    db.commit()
    if how == "recovery":
        send_email(user.email, "A recovery code was used to sign in to FoodFlow AI",
                   f"A recovery code was used to sign in. You have {mfa.recovery_left(user.recovery_codes)} left. "
                   "If this wasn't you, change your password and turn two-step login off and on again.")
    return LoginResponse(**_login_payload(user, tokens))
