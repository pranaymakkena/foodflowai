"""
Transactional email over SMTP (works with SendGrid, Azure Communication Services,
Amazon SES, Postmark…). With SMTP_HOST unset, email is disabled: nothing is sent
and token-bearing links are never written to logs.
"""
import logging
import smtplib
from email.message import EmailMessage

from app.config import settings

logger = logging.getLogger("uvicorn.error")


def email_enabled() -> bool:
    return bool(settings.SMTP_HOST)


def send_email(to: str, subject: str, body: str) -> bool:
    if not email_enabled():
        logger.info("[Email] Not configured; skipped message '%s'", subject)
        return False
    msg = EmailMessage()
    msg["From"] = settings.EMAIL_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as s:
            s.starttls()
            if settings.SMTP_USER:
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            s.send_message(msg)
        return True
    except Exception as exc:  # never include the body (it contains tokens)
        logger.warning("[Email] Send failed for '%s': %s", subject, type(exc).__name__)
        return False


def link(path: str) -> str:
    return settings.APP_BASE_URL.rstrip("/") + path
