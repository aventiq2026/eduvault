from typing import Any
from sqlalchemy.orm import Session
from app.models.user import AuditLog, Notification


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
    return note
