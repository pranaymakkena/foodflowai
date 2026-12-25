"""
Two-step login with an authenticator app (TOTP, RFC 6238), plus one-time recovery codes.

Codes: 6 digits, 30-second steps, HMAC-SHA1 (what Google Authenticator, Microsoft Authenticator, Authy, 1Password and
others all use). A code is accepted for the current step or one step either side (clock drift), and never twice:
the last accepted step is stored and anything at or before it is refused.
The secret is stored encrypted (Fernet). Its key is MFA_ENCRYPTION_KEY when set; otherwise it is derived from
JWT_SECRET, so rotating JWT_SECRET without MFA_ENCRYPTION_KEY would make saved secrets unreadable (people would use
a recovery code). Set MFA_ENCRYPTION_KEY in production so the two can be rotated separately.
Recovery codes: 10 one-time codes (XXXXX-XXXXX). Only a keyed hash (HMAC-SHA256 with a key derived from the same
secret) is stored, so a leaked database does not reveal them. Using one removes it.
Guessing: after 5 wrong codes the account's second step is locked for 15 minutes.
"""
import base64
import hashlib
import hmac
import json
import secrets
import struct
import time
from typing import List, Optional, Tuple
from urllib.parse import quote

from cryptography.fernet import Fernet, InvalidToken

from app.config import settings

STEP = 30
DIGITS = 6
WINDOW = 1
MAX_FAILURES = 5
LOCK_MINUTES = 15
RECOVERY_COUNT = 10
RECOVERY_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"        # no 0/O/1/I/L
ISSUER = "FoodFlow AI"


# ---------------------------------------------------------------------------
# Secret storage
# ---------------------------------------------------------------------------
def _fernet() -> Fernet:
    if settings.MFA_ENCRYPTION_KEY:
        return Fernet(settings.MFA_ENCRYPTION_KEY.encode())
    key = hashlib.sha256(b"foodflow-mfa-v1|" + settings.JWT_SECRET.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt_secret(secret: str) -> str:
    return _fernet().encrypt(secret.encode()).decode()


def decrypt_secret(token: Optional[str]) -> Optional[str]:
    if not token:
        return None
    try:
        return _fernet().decrypt(token.encode()).decode()
    except (InvalidToken, ValueError):
        return None


def _recovery_key() -> bytes:
    return hashlib.sha256(b"foodflow-recovery-v1|" + (settings.MFA_ENCRYPTION_KEY or settings.JWT_SECRET).encode()).digest()


# ---------------------------------------------------------------------------
# TOTP
# ---------------------------------------------------------------------------
def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _hotp(secret_b32: str, counter: int) -> str:
    key = base64.b32decode(secret_b32 + "=" * (-len(secret_b32) % 8), casefold=True)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % (10 ** DIGITS)
    return str(code).zfill(DIGITS)


def totp_at(secret_b32: str, now: Optional[float] = None) -> str:
    return _hotp(secret_b32, int((now if now is not None else time.time()) // STEP))


def verify_totp(secret_b32: str, code: str, last_step: int = 0, now: Optional[float] = None) -> Optional[int]:
    """Returns the matching step (store it as the new last_step), or None when the code is wrong or already used."""
    code = "".join(ch for ch in (code or "") if ch.isdigit())
    if len(code) != DIGITS:
        return None
    step_now = int((now if now is not None else time.time()) // STEP)
    for step in range(step_now - WINDOW, step_now + WINDOW + 1):
        if step > (last_step or 0) and hmac.compare_digest(_hotp(secret_b32, step), code):
            return step
    return None


def otpauth_uri(secret_b32: str, email: str) -> str:
    return (f"otpauth://totp/{quote(ISSUER)}:{quote(email)}?secret={secret_b32}&issuer={quote(ISSUER)}"
            f"&algorithm=SHA1&digits={DIGITS}&period={STEP}")


def qr_svg(data: str) -> str:
    import io
    import qrcode
    import qrcode.image.svg
    buf = io.BytesIO()
    qrcode.make(data, image_factory=qrcode.image.svg.SvgPathImage, box_size=8, border=2).save(buf)
    return buf.getvalue().decode("utf-8")


# ---------------------------------------------------------------------------
# Recovery codes
# ---------------------------------------------------------------------------
def _normalize(code: str) -> str:
    return "".join(ch for ch in (code or "").upper() if ch.isalnum())


def _hash_recovery(code: str) -> str:
    return hmac.new(_recovery_key(), _normalize(code).encode(), hashlib.sha256).hexdigest()


def new_recovery_codes() -> Tuple[List[str], str]:
    """(codes to show once, JSON list of hashes to store)."""
    codes = ["".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(10)) for _ in range(RECOVERY_COUNT)]
    shown = [f"{c[:5]}-{c[5:]}" for c in codes]
    return shown, json.dumps([_hash_recovery(c) for c in shown])


def use_recovery_code(stored_json: Optional[str], code: str) -> Optional[str]:
    """If the code is one of the stored ones, returns the stored list without it; otherwise None."""
    norm = _normalize(code)
    if len(norm) != 10:
        return None
    try:
        hashes = json.loads(stored_json or "[]")
    except ValueError:
        return None
    h = _hash_recovery(norm)
    for i, existing in enumerate(hashes):
        if hmac.compare_digest(existing, h):
            return json.dumps(hashes[:i] + hashes[i + 1:])
    return None


def recovery_left(stored_json: Optional[str]) -> int:
    try:
        return len(json.loads(stored_json or "[]"))
    except ValueError:
        return 0
