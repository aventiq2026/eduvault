from unittest.mock import MagicMock

from app.services.email_service import is_email_configured, send_email
from app.workers.celery_app import send_notification_async


def test_send_email_skips_when_unconfigured(monkeypatch):
    monkeypatch.setattr("app.services.email_service.settings.SMTP_HOST", "")
    assert not is_email_configured()
    assert send_email("student@example.edu", "Test Subject", "Hello") is False


def test_send_email_starttls_and_ssl(monkeypatch):
    monkeypatch.setattr("app.services.email_service.settings.SMTP_HOST", "smtp.example.com")
    monkeypatch.setattr("app.services.email_service.settings.SMTP_PORT", 587)
    monkeypatch.setattr("app.services.email_service.settings.SMTP_USER", "mailer@example.com")
    monkeypatch.setattr("app.services.email_service.settings.SMTP_PASSWORD", "secret")
    monkeypatch.setattr("app.services.email_service.settings.SMTP_USE_TLS", True)
    monkeypatch.setattr("app.services.email_service.settings.SMTP_USE_SSL", False)

    fake_server = MagicMock()
    fake_ctx = MagicMock()
    fake_ctx.__enter__.return_value = fake_server
    monkeypatch.setattr("app.services.email_service.smtplib.SMTP", lambda *a, **kw: fake_ctx)

    assert send_email("student@example.edu", "Verify Email", "Click here\nThanks") is True
    fake_server.starttls.assert_called_once()
    fake_server.login.assert_called_once_with("mailer@example.com", "secret")
    fake_server.send_message.assert_called_once()

    # SSL mode
    monkeypatch.setattr("app.services.email_service.settings.SMTP_USE_SSL", True)
    monkeypatch.setattr("app.services.email_service.settings.SMTP_PORT", 465)
    fake_ssl_server = MagicMock()
    fake_ssl_ctx = MagicMock()
    fake_ssl_ctx.__enter__.return_value = fake_ssl_server
    monkeypatch.setattr("app.services.email_service.smtplib.SMTP_SSL", lambda *a, **kw: fake_ssl_ctx)

    assert send_email("student@example.edu", "Reset Password", "Use token") is True
    fake_ssl_server.login.assert_called_once()
    fake_ssl_server.send_message.assert_called_once()


def test_celery_send_notification_async_uses_direct_email(monkeypatch):
    sent_calls = []

    def fake_send(to_email, subject, message, html_body=None):
        sent_calls.append((to_email, subject, message))
        return True

    monkeypatch.setattr("app.services.email_service.send_email", fake_send)
    res = send_notification_async(
        user_id="u-123",
        title="Transcript Issued",
        message="Your official transcript is ready.",
        channel="email",
        to_email="grad@example.edu",
    )
    assert res["status"] == "sent"
    assert sent_calls == [("grad@example.edu", "Transcript Issued", "Your official transcript is ready.")]
