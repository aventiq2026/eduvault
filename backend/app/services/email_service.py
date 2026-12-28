"""SMTP email delivery service for transactional notifications and auth emails."""
from __future__ import annotations

import html
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


def _render_html(subject: str, message: str) -> str:
    safe_subject = html.escape(subject)
    safe_body = "<br>".join(html.escape(line) for line in message.splitlines())
    return (
        "<!DOCTYPE html><html><body style=\"font-family:Arial,sans-serif;background:#f8fafc;padding:24px;color:#0f172a;\">"
        "<div style=\"max-width:560px;margin:0 auto;background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:24px;\">"
        f"<div style=\"font-size:13px;font-weight:700;letter-spacing:0.06em;color:#2563eb;margin-bottom:12px;\">{html.escape(settings.APP_NAME)}</div>"
        f"<h2 style=\"margin:0 0 12px 0;font-size:18px;color:#0f172a;\">{safe_subject}</h2>"
        f"<p style=\"margin:0 0 20px 0;font-size:14px;line-height:1.6;color:#334155;\">{safe_body}</p>"
        "<hr style=\"border:none;border-top:1px solid #e2e8f0;margin:20px 0;\">"
        f"<div style=\"font-size:12px;color:#64748b;\">{html.escape(settings.APP_TAGLINE)}</div>"
        "</div></body></html>"
    )


def is_email_configured() -> bool:
    return bool((settings.SMTP_HOST or "").strip())


def send_email(to_email: str, subject: str, message: str, html_body: str | None = None) -> bool:
    """Send a transactional email via SMTP. Returns True if sent, False if skipped/unconfigured."""
    host = (settings.SMTP_HOST or "").strip()
    recipient = (to_email or "").strip()
    if not host or not recipient:
        return False

    msg = EmailMessage()
    from_name = (settings.SMTP_FROM_NAME or settings.APP_NAME).strip()
    from_email = (settings.SMTP_FROM_EMAIL or "noreply@eduvault.org").strip()
    msg["Subject"] = subject
    msg["From"] = f"{from_name} <{from_email}>"
    msg["To"] = recipient
    msg.set_content(message)
    msg.add_alternative(html_body or _render_html(subject, message), subtype="html")

    try:
        if settings.SMTP_USE_SSL:
            with smtplib.SMTP_SSL(host, settings.SMTP_PORT, timeout=15) as server:
                if settings.SMTP_USER and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, settings.SMTP_PORT, timeout=15) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls()
                if settings.SMTP_USER and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.send_message(msg)
        return True
    except Exception as exc:
        logger.warning("SMTP email delivery failed for %s: %s", recipient, exc)
        return False
