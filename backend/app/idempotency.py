"""
Idempotency-Key support, so the offline Kitchen mode queue can safely resend.

A phone that saved an entry while offline sends it again when the connection comes back. If the first try did
reach the server but the answer was lost, sending again would save it twice. Requests that carry an
`Idempotency-Key` header (POST, PUT, PATCH, with a valid login) are remembered for KEEP_HOURS: the same user sending
the same key again to the same path gets the first answer back and nothing is saved twice.
Only successful (2xx) answers are remembered, so a failed try can be retried. Keys are per user (the token's
subject), so a refreshed login still matches.
"""
import json
import logging
import random
import re
from datetime import datetime, timedelta, timezone

from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.auth import decode_token
from app.database import SessionLocal
from app.models.db_models import IdempotencyRecord

logger = logging.getLogger("uvicorn.error")
KEEP_HOURS = 48
MAX_BODY = 256 * 1024
KEY_RE = re.compile(r"^[A-Za-z0-9_.:-]{8,100}$")
METHODS = ("POST", "PUT", "PATCH")


def _user_id(request: Request):
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return None
    payload = decode_token(auth.split(" ", 1)[1].strip())
    try:
        return int(payload["sub"]) if payload and payload.get("type", "access") == "access" else None
    except (KeyError, TypeError, ValueError):
        return None


def _lookup(user_id: int, key: str):
    db = SessionLocal()
    try:
        r = db.query(IdempotencyRecord).filter(IdempotencyRecord.user_id == user_id,
                                               IdempotencyRecord.key == key).first()
        if r is None:
            return None
        return r.method, r.path, r.status_code, r.body, r.content_type
    finally:
        db.close()


def _save(user_id: int, key: str, method: str, path: str, status: int, body: bytes, content_type: str):
    db = SessionLocal()
    try:
        db.add(IdempotencyRecord(user_id=user_id, key=key, method=method, path=path, status_code=status,
                                 body=body.decode("utf-8", "replace"), content_type=content_type))
        if random.random() < 0.05:
            cutoff = datetime.now(timezone.utc) - timedelta(hours=KEEP_HOURS)
            db.query(IdempotencyRecord).filter(IdempotencyRecord.created_at < cutoff).delete()
        db.commit()
    except Exception as e:                    # a duplicate from a race: the first one wins
        db.rollback()
        logger.info("idempotency record not saved: %s", e)
    finally:
        db.close()


class IdempotencyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        key = request.headers.get("idempotency-key")
        if request.method not in METHODS or not key:
            return await call_next(request)
        if not KEY_RE.match(key):
            return Response(json.dumps({"detail": "Idempotency-Key must be 8-100 letters, digits or - _ . :"}),
                            status_code=400, media_type="application/json")
        user_id = _user_id(request)
        if user_id is None:
            return await call_next(request)
        path = request.url.path
        found = await run_in_threadpool(_lookup, user_id, key)
        if found:
            method, old_path, status, body, ctype = found
            if method != request.method or old_path != path:
                return Response(json.dumps({"detail": "This Idempotency-Key was already used for another request."}),
                                status_code=422, media_type="application/json")
            return Response(body, status_code=status, media_type=ctype or "application/json",
                            headers={"Idempotent-Replay": "true"})
        response = await call_next(request)
        if not 200 <= response.status_code < 300:
            return response
        chunks = []
        size = 0
        async for chunk in response.body_iterator:
            chunks.append(chunk)
            size += len(chunk)
        body = b"".join(chunks)
        headers = {k: v for k, v in response.headers.items() if k.lower() != "content-length"}
        if size <= MAX_BODY:
            await run_in_threadpool(_save, user_id, key, request.method, path, response.status_code, body,
                                    response.media_type or response.headers.get("content-type"))
        return Response(body, status_code=response.status_code, headers=headers, media_type=response.media_type)
