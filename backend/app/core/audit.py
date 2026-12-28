import logging
import threading
from typing import Any
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.user import AuditLog, Notification, User
from app.services.email_service import is_email_configured, send_email

logger = logging.getLogger(__name__)


def record_audit_log(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    actor_user_id: str | None = None,
    institution_id: str | None = None,
    ip_address: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_user_id=actor_user_id,
        institution_id=institution_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip_address,
        details_json=details or {},
    )
    db.add(entry)
    return entry


def notify_user(
    db: Session,
    *,
    user_id: str,
    title: str,
    message: str,
    category: str = "general",
    channel: str = "in_app",
    metadata: dict[str, Any] | None = None,
) -> Notification:
    note = Notification(
        user_id=user_id,
        title=title,
        message=message,
        category=category,
        channel=channel,
        metadata_json=metadata or {},
    )
    db.add(note)

    if is_email_configured() and (settings.APP_ENV or "").lower() != "test":
        user = db.get(User, user_id)
        if user and user.email and user.is_active:
            try:
                from app.workers.celery_app import send_notification_async

                send_notification_async.delay(
                    user_id=user_id,
                    title=title,
                    message=message,
                    channel="email",
                    to_email=user.email,
                )
            except Exception as exc:
                logger.debug("Celery queue unavailable (%s); sending email in background thread.", exc)
                threading.Thread(
                    target=send_email,
                    args=(user.email, title, message),
                    daemon=True,
                ).start()

    return note
