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
def send_notification_async(user_id: str, title: str, message: str, channel: str = "email") -> dict:
    # Integration point for SES/SendGrid/Twilio/FCM in production
    return {"status": "queued", "user_id": user_id, "channel": channel, "title": title}
