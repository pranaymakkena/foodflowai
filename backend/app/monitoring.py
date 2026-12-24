"""
Error monitoring and the numbers behind the public status page.

Sentry (optional): set SENTRY_DSN and the API reports unhandled server errors and the browser's own errors. Nothing is
sent without a DSN, and the package is only imported when there is one. It is set up to leave personal data out:
no default PII, no request bodies, no cookies, no authorization headers, no local variables, and query strings are
removed from URLs (reset links carry tokens). Azure Application Insights can be used instead, with no code, by turning
on auto-instrumentation for the App Service in the Azure portal.
Request counters (in this process only): requests and server errors per minute for the last hour. With several worker
processes each one counts its own traffic, so the status page's error rate is a sample, not an exact total.
Browser errors: the app posts uncaught errors to POST /monitoring/client-errors (see app.routers.status). They are
cleaned, de-duplicated, logged and forwarded to Sentry when it is on.
"""
import hashlib
import logging
import os
import re
import threading
import time
from typing import Optional

from app.config import settings

logger = logging.getLogger("uvicorn.error")
STARTED_AT = time.time()
_sentry_on = False
_lock = threading.Lock()
_minutes: dict = {}                      # minute number -> [requests, server errors]
_client_seen: dict = {}                  # fingerprint -> last time reported
CLIENT_DEDUPE_SECONDS = 600
SENSITIVE = re.compile(r"authorization|cookie|api[-_]?key|password|token|secret|signature", re.I)


def sentry_enabled() -> bool:
    return _sentry_on


def scrub_event(event: dict, hint=None) -> dict:
    """Sentry before_send: remove anything that could carry personal or secret data."""
    req = event.get("request") or {}
    req.pop("cookies", None)
    req.pop("data", None)
    req.pop("query_string", None)
    if "url" in req:
        req["url"] = str(req["url"]).split("?")[0].split("#")[0]
    headers = req.get("headers")
    if isinstance(headers, dict):
        req["headers"] = {k: ("[removed]" if SENSITIVE.search(k) else v) for k, v in headers.items()}
    event.pop("user", None)
    extra = event.get("extra")
    if isinstance(extra, dict):
        event["extra"] = {k: ("[removed]" if SENSITIVE.search(str(k)) else v) for k, v in extra.items()}
    return event


def init_sentry() -> bool:
    global _sentry_on
    if not settings.SENTRY_DSN:
        return False
    try:
        import sentry_sdk
    except ImportError:
        logger.warning("[Monitoring] SENTRY_DSN is set but the sentry-sdk package is not installed")
        return False
    sentry_sdk.init(dsn=settings.SENTRY_DSN, environment=settings.ENVIRONMENT, release=os.getenv("GIT_SHA") or None,
                    traces_sample_rate=max(0.0, min(1.0, settings.SENTRY_TRACES_SAMPLE_RATE)),
                    send_default_pii=False, include_local_variables=False, max_request_body_size="never",
                    before_send=scrub_event)
    _sentry_on = True
    logger.info("[Monitoring] Sentry error reporting is on")
    return True


def capture_exception(exc: BaseException) -> None:
    if not _sentry_on:
        return
    try:
        import sentry_sdk
        sentry_sdk.capture_exception(exc)
    except Exception:                    # monitoring must never break a request
        logger.debug("[Monitoring] could not report an exception", exc_info=True)


# ---------------------------------------------------------------------------
# Request counters
# ---------------------------------------------------------------------------
def record_request(status: int, now: Optional[float] = None) -> None:
    minute = int((now if now is not None else time.time()) // 60)
    with _lock:
        row = _minutes.setdefault(minute, [0, 0])
        row[0] += 1
        if status >= 500:
            row[1] += 1
        for old in [m for m in _minutes if m < minute - 61]:
            del _minutes[old]


def recent(minutes: int = 15, now: Optional[float] = None):
    """(requests, server errors) in the last `minutes`."""
    cur = int((now if now is not None else time.time()) // 60)
    with _lock:
        rows = [v for m, v in _minutes.items() if cur - minutes < m <= cur]
    return sum(r[0] for r in rows), sum(r[1] for r in rows)


def api_state(requests: int, errors: int) -> str:
    """operational | degraded | outage from the share of server errors, once there is enough traffic to judge."""
    if requests < 30:
        return "operational"
    share = errors / requests
    return "outage" if share >= 0.25 else "degraded" if share >= 0.05 else "operational"


# ---------------------------------------------------------------------------
# Errors reported by the browser
# ---------------------------------------------------------------------------
def clean_url(url: Optional[str]) -> str:
    return (url or "").split("?")[0].split("#")[0][:300]


def report_client_error(message: str, stack: Optional[str], url: Optional[str], kind: str = "error",
                        now: Optional[float] = None) -> bool:
    """Log (and forward to Sentry) a browser error unless the same one was reported in the last 10 minutes."""
    message = (message or "")[:500]
    stack = (stack or "")[:3000]
    url = clean_url(url)
    fp = hashlib.sha1(f"{kind}|{message}|{stack[:200]}|{url}".encode()).hexdigest()[:16]
    t = now if now is not None else time.time()
    with _lock:
        last = _client_seen.get(fp)
        if last is not None and t - last < CLIENT_DEDUPE_SECONDS:
            return False
        _client_seen[fp] = t
        if len(_client_seen) > 2000:
            for k in sorted(_client_seen, key=_client_seen.get)[:1000]:
                del _client_seen[k]
    logger.error("[ClientError] %s %s at %s | %s", kind, message, url, stack.replace("\n", " | ")[:600])
    if _sentry_on:
        try:
            import sentry_sdk
            with sentry_sdk.new_scope() as scope:
                scope.set_tag("source", "browser")
                scope.set_tag("page", url)
                scope.fingerprint = ["browser", fp]
                sentry_sdk.capture_message(f"{kind}: {message}", level="error")
        except Exception:
            logger.debug("[Monitoring] could not forward a browser error", exc_info=True)
    return True
