from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "eduvault_workers",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
)


@celery_app.task(name="eduvault.send_notification_async")
def send_notification_async(
    user_id: str,
    title: str,
    message: str,
    channel: str = "email",
    to_email: str | None = None,
) -> dict:
    from app.core.database import SessionLocal
    from app.models.user import User
    from app.services.email_service import send_email

    recipient = (to_email or "").strip()
    if not recipient:
        db = SessionLocal()
        try:
            user = db.get(User, user_id)
            if user and user.email:
                recipient = user.email
        finally:
            db.close()

    sent = send_email(recipient, title, message) if recipient else False
    return {"status": "sent" if sent else "skipped", "user_id": user_id, "channel": channel, "title": title}
