"""Billing domain service: checkout creation and idempotent payment settlement."""
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.audit import notify_user, record_audit_log
from app.models.billing import Payment, Subscription, SubscriptionPlan
from app.models.credential import StudentVerificationPin, TranscriptRequest
from app.models.user import User
from app.services.payments import PaymentProviderError, WebhookEvent, payment_gateway, to_minor_units


def create_checkout(
    db: Session,
    *,
    user: User,
    amount: float,
    currency: str,
    purpose: str,
    metadata: dict[str, Any],
    country: str | None = None,
    provider: str | None = None,
    institution_id: str | None = None,
    organization_id: str | None = None,
    split_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Checkout amount must be greater than zero.")
    chosen = payment_gateway.select_provider(country=country, preferred=provider)
    try:
        init = payment_gateway.initialize_checkout(
            provider=chosen,
            amount=amount,
            currency=currency,
            customer_email=user.email,
            purpose=purpose,
            metadata=metadata,
            split_config=split_config,
        )
    except PaymentProviderError as exc:
        raise HTTPException(status_code=502, detail=f"Payment provider error: {exc}")

    invoice_no = f"INV-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"
    payment = Payment(
        user_id=user.id,
        institution_id=institution_id,
        organization_id=organization_id,
        amount=amount,
        currency=currency.upper(),
        provider=chosen,
        provider_reference=init["provider_reference"],
        status="pending",
        purpose=purpose,
        invoice_number=invoice_no,
        metadata_json={
            **metadata,
            "provider_session_id": init.get("provider_session_id"),
            "mode": init["mode"],
            **({"split": init["split"]} if init.get("split") else {}),
        },
    )
    db.add(payment)
    record_audit_log(
        db,
        action="payment.checkout_initialized",
        resource_type="payment",
        resource_id=init["provider_reference"],
        actor_user_id=user.id,
        institution_id=institution_id,
        details={"provider": chosen, "amount": amount, "currency": currency.upper(), "mode": init["mode"]},
    )
    db.commit()
    return {"payment_id": payment.id, "invoice_number": invoice_no, **init}


def settle_payment(db: Session, payment: Payment, event: WebhookEvent, source: str) -> Payment:
    """Apply a verified provider outcome. Idempotent: a succeeded payment is never re-processed."""
    if payment.status == "succeeded":
        return payment
    if event.status is None:
        return payment

    if event.status == "succeeded":
        expected_minor = to_minor_units(payment.amount, payment.currency)
        if event.amount_minor is not None and int(event.amount_minor) != expected_minor:
            payment.status = "failed"
            payment.metadata_json = {**payment.metadata_json, "failure_reason": "amount_mismatch", "received_minor": event.amount_minor}
            record_audit_log(
                db,
                action="payment.amount_mismatch",
                resource_type="payment",
                resource_id=payment.id,
                institution_id=payment.institution_id,
                details={"expected_minor": expected_minor, "received_minor": event.amount_minor, "source": source},
            )
            db.commit()
            return payment
        if event.currency and event.currency.upper() != payment.currency.upper():
            payment.status = "failed"
            payment.metadata_json = {**payment.metadata_json, "failure_reason": "currency_mismatch"}
            db.commit()
            return payment

        now = datetime.now(timezone.utc)
        payment.status = "succeeded"
        payment.paid_at = now
        meta = payment.metadata_json or {}

        plan_id = meta.get("plan_id")
        plan = db.get(SubscriptionPlan, plan_id) if plan_id else None
        if plan:
            days = 365 if plan.billing_interval == "yearly" else 30
            existing = (
                db.query(Subscription)
                .filter(
                    Subscription.plan_id == plan.id,
                    Subscription.status == "active",
                    Subscription.institution_id == payment.institution_id,
                    Subscription.organization_id == payment.organization_id,
                    Subscription.user_id == payment.user_id,
                )
                .first()
            )
            if existing:
                base = existing.current_period_end if existing.current_period_end.tzinfo else existing.current_period_end.replace(tzinfo=timezone.utc)
                existing.current_period_end = max(base, now) + timedelta(days=days)
                payment.subscription_id = existing.id
            else:
                sub = Subscription(
                    plan_id=plan.id,
                    institution_id=payment.institution_id,
                    organization_id=payment.organization_id,
                    user_id=payment.user_id,
                    status="active",
                    current_period_start=now,
                    current_period_end=now + timedelta(days=days),
                    provider=payment.provider,
                    provider_sub_id=payment.provider_reference,
                )
                db.add(sub)
                db.flush()
                payment.subscription_id = sub.id

        tr_id = meta.get("transcript_request_id")
        if tr_id:
            tr = db.get(TranscriptRequest, tr_id)
            if tr:
                tr.payment_status = "paid"

        pin_id = meta.get("verification_pin_id")
        if pin_id:
            pin = db.get(StudentVerificationPin, pin_id)
            if pin:
                pin.payment_status = "paid"
                pin.payment_id = payment.id
                pin.is_active = True
                if not pin.expires_at:
                    pin.expires_at = now + timedelta(days=90)

        if payment.user_id:
            notify_user(
                db,
                user_id=payment.user_id,
                title="Payment Confirmed",
                message=f"Payment {payment.invoice_number} ({payment.currency} {payment.amount:.2f}) was successful.",
                category="billing",
            )
    else:
        payment.status = "failed"
        if payment.user_id:
            notify_user(
                db,
                user_id=payment.user_id,
                title="Payment Failed",
                message=f"Payment {payment.invoice_number} could not be completed. Please try again.",
                category="billing",
            )

    record_audit_log(
        db,
        action=f"payment.{payment.status}",
        resource_type="payment",
        resource_id=payment.id,
        institution_id=payment.institution_id,
        details={"provider": payment.provider, "reference": payment.provider_reference, "source": source},
    )
    db.commit()
    return payment
