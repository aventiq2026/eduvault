import json
import secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.core.audit import notify_user, record_audit_log
from app.core.config import settings
from app.core.database import get_db
from app.core.deps import assert_institution_access, get_current_user, require_platform_roles
from app.models.academic import AcademicResult, Student
from app.models.billing import Payment, Subscription, SubscriptionPlan
from app.models.credential import Credential, Organization, TranscriptRequest, VerificationRequest
from app.models.institution import Department, Institution
from app.models.user import AuditLog, Notification, PlatformSetting, SupportTicket, User
from app.services.billing_service import create_checkout, settle_payment
from app.services.currency import currency_for_country, localize_plan_dict, localize_usd_amount
from app.services.payments import WebhookEvent, payment_gateway, to_minor_units
from app.services.pdf_transcript import generate_simple_document_pdf

router = APIRouter(tags=["Billing, Analytics, Notifications & Admin"])


class PlanCreate(BaseModel):
    code: str = Field(min_length=2, max_length=60)
    name: str
    target_type: str = Field(pattern="^(institution|student|employer)$")
    billing_interval: str = Field(default="monthly", pattern="^(monthly|yearly|pay_as_you_go)$")
    price_amount: float = Field(ge=0)
    currency: str = "USD"
    student_limit: int | None = None
    verification_limit: int | None = None
    features: list[str] = Field(default_factory=list)


class CheckoutCreate(BaseModel):
    plan_code: str
    provider: str | None = None
    country: str | None = None
    localize_currency: bool = False
    institution_id: str | None = None
    organization_id: str | None = None


class TicketCreate(BaseModel):
    subject: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=5)
    priority: str = Field(default="normal", pattern="^(low|normal|high|urgent)$")
    institution_id: str | None = None


class SettingUpdate(BaseModel):
    value_json: dict


@router.get("/billing/plans")
def list_plans(
    target_type: str | None = None,
    country: str | None = None,
    currency: str | None = None,
    db: Session = Depends(get_db),
):
    q = db.query(SubscriptionPlan).filter(SubscriptionPlan.is_active.is_(True))
    if target_type:
        q = q.filter(SubscriptionPlan.target_type == target_type)
    out = []
    for p in q.order_by(SubscriptionPlan.price_amount.asc()).all():
        base = {
            "id": p.id,
            "code": p.code,
            "name": p.name,
            "target_type": p.target_type,
            "billing_interval": p.billing_interval,
            "price_amount": p.price_amount,
            "currency": p.currency,
            "student_limit": p.student_limit,
            "verification_limit": p.verification_limit,
            "features": p.features_json,
        }
        out.append(localize_plan_dict(base, country=country, currency_override=currency))
    return out


@router.post("/billing/plans", status_code=status.HTTP_201_CREATED)
def create_plan(
    payload: PlanCreate,
    admin: User = Depends(require_platform_roles({"super_admin", "finance_officer"})),
    db: Session = Depends(get_db),
):
    if db.query(SubscriptionPlan).filter(SubscriptionPlan.code == payload.code).first():
        raise HTTPException(status_code=409, detail="Plan code already exists.")
    plan = SubscriptionPlan(
        code=payload.code.lower().strip(),
        name=payload.name.strip(),
        target_type=payload.target_type,
        billing_interval=payload.billing_interval,
        price_amount=payload.price_amount,
        currency=payload.currency.upper(),
        student_limit=payload.student_limit,
        verification_limit=payload.verification_limit,
        features_json=payload.features,
    )
    db.add(plan)
    db.commit()
    return {"id": plan.id, "code": plan.code, "name": plan.name}


@router.post("/billing/checkout")
def initialize_checkout(
    payload: CheckoutCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = db.query(SubscriptionPlan).filter(SubscriptionPlan.code == payload.plan_code, SubscriptionPlan.is_active.is_(True)).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Subscription plan not found.")

    # Subscriber authorization: institution plans need institution admin; employer plans need org ownership
    if plan.target_type == "institution":
        if not payload.institution_id:
            raise HTTPException(status_code=400, detail="institution_id is required for institutional plans.")
        assert_institution_access(db, user, payload.institution_id, allowed_roles={"institution_admin"})
    if plan.target_type == "employer":
        if not payload.organization_id:
            raise HTTPException(status_code=400, detail="organization_id is required for employer plans.")
        org = db.get(Organization, payload.organization_id)
        if not org or (org.owner_user_id != user.id and user.role != "super_admin"):
            raise HTTPException(status_code=403, detail="You do not manage this organization.")

    checkout_amount = plan.price_amount
    checkout_currency = plan.currency
    if payload.localize_currency and payload.country:
        target_curr = currency_for_country(payload.country)
        if target_curr != plan.currency.upper():
            checkout_amount, _ = localize_usd_amount(plan.price_amount, target_curr)
            checkout_currency = target_curr

    return create_checkout(
        db,
        user=user,
        amount=checkout_amount,
        currency=checkout_currency,
        purpose=f"Subscription: {plan.name}",
        metadata={"plan_id": plan.id, "plan_code": plan.code},
        country=payload.country,
        provider=payload.provider,
        institution_id=payload.institution_id,
        organization_id=payload.organization_id,
    )


@router.post("/billing/webhooks/{provider}")
async def payment_webhook(
    provider: str,
    request: Request,
    x_signature: str | None = Header(default=None, alias="X-Signature"),
    x_paystack_signature: str | None = Header(default=None, alias="x-paystack-signature"),
    stripe_signature: str | None = Header(default=None, alias="Stripe-Signature"),
    verif_hash: str | None = Header(default=None, alias="verif-hash"),
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    sig = x_signature or x_paystack_signature or stripe_signature or verif_hash
    if not payment_gateway.verify_webhook_signature(provider, raw_body, sig):
        raise HTTPException(status_code=401, detail="Invalid payment webhook signature.")

    try:
        data = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="Malformed webhook payload.")
    event = payment_gateway.parse_webhook_event(provider, data)
    if not event.reference:
        return {"status": "ignored"}
    payment = db.query(Payment).filter(Payment.provider_reference == event.reference).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment reference not found.")
    if payment.provider != provider.lower():
        raise HTTPException(status_code=400, detail="Provider mismatch for this payment.")

    # Defense in depth: when a live key exists, re-confirm the outcome directly with the provider API
    if event.status == "succeeded" and payment_gateway.has_live_key(payment.provider):
        try:
            event = payment_gateway.verify_transaction(
                payment.provider,
                payment.provider_reference,
                event.provider_session_id or (payment.metadata_json or {}).get("provider_session_id"),
            )
        except Exception:
            raise HTTPException(status_code=502, detail="Unable to confirm transaction with provider.")

    settle_payment(db, payment, event, source="webhook")
    return {"status": payment.status, "invoice_number": payment.invoice_number}


@router.post("/billing/payments/{reference}/verify")
def verify_payment_status(
    reference: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Called after the provider redirects back. Status is confirmed server-side with the provider API."""
    payment = db.query(Payment).filter(Payment.provider_reference == reference).first()
    if not payment or (payment.user_id != user.id and user.role not in {"super_admin", "finance_officer"}):
        raise HTTPException(status_code=404, detail="Payment not found.")
    if payment.status == "pending" and payment_gateway.has_live_key(payment.provider):
        try:
            event = payment_gateway.verify_transaction(
                payment.provider, payment.provider_reference, (payment.metadata_json or {}).get("provider_session_id")
            )
            settle_payment(db, payment, event, source="api_verify")
        except Exception:
            pass
    return _serialize_payment(payment)


@router.post("/billing/sandbox/{reference}/complete")
def sandbox_complete_payment(
    reference: str,
    outcome: str = "succeeded",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """DEVELOPMENT SANDBOX ONLY. Disabled in production and whenever a live provider key is configured."""
    payment = db.query(Payment).filter(Payment.provider_reference == reference).first()
    if not payment or payment.user_id != user.id:
        raise HTTPException(status_code=404, detail="Payment not found.")
    if not payment_gateway.sandbox_allowed(payment.provider):
        raise HTTPException(status_code=403, detail="Sandbox payments are disabled in this environment.")
    if outcome not in {"succeeded", "failed"}:
        raise HTTPException(status_code=400, detail="Invalid sandbox outcome.")
    event = WebhookEvent(
        reference=reference,
        status=outcome,
        amount_minor=to_minor_units(payment.amount, payment.currency),
        currency=payment.currency,
    )
    settle_payment(db, payment, event, source="sandbox")
    return _serialize_payment(payment)


def _serialize_payment(p: Payment) -> dict:
    return {
        "id": p.id,
        "invoice_number": p.invoice_number,
        "amount": p.amount,
        "currency": p.currency,
        "provider": p.provider,
        "provider_reference": p.provider_reference,
        "status": p.status,
        "purpose": p.purpose,
        "mode": (p.metadata_json or {}).get("mode"),
        "paid_at": p.paid_at.isoformat() if p.paid_at else None,
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }


@router.get("/billing/history")
def billing_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q_pay = db.query(Payment)
    q_sub = db.query(Subscription)
    if user.role not in {"super_admin", "finance_officer"}:
        q_pay = q_pay.filter(Payment.user_id == user.id)
        q_sub = q_sub.filter(Subscription.user_id == user.id)
    payments = q_pay.order_by(Payment.created_at.desc()).all()
    subs = q_sub.order_by(Subscription.created_at.desc()).all()
    return {
        "subscriptions": [
            {
                "id": s.id,
                "plan_id": s.plan_id,
                "status": s.status,
                "provider": s.provider,
                "current_period_end": s.current_period_end.isoformat() if s.current_period_end else None,
            }
            for s in subs
        ],
        "payments": [
            {
                "id": p.id,
                "invoice_number": p.invoice_number,
                "amount": p.amount,
                "currency": p.currency,
                "provider": p.provider,
                "provider_reference": p.provider_reference,
                "status": p.status,
                "purpose": p.purpose,
                "paid_at": p.paid_at.isoformat() if p.paid_at else None,
            }
            for p in payments
        ],
    }


@router.get("/notifications")
def list_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    notes = db.query(Notification).filter(Notification.user_id == user.id).order_by(Notification.created_at.desc()).limit(50).all()
    return [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "category": n.category,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat() if n.created_at else None,
        }
        for n in notes
    ]


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    note = db.query(Notification).filter(Notification.id == notification_id, Notification.user_id == user.id).first()
    if note:
        note.is_read = True
        db.commit()
    return {"id": notification_id, "is_read": True}


class PlanUpdate(BaseModel):
    name: str | None = None
    price_amount: float | None = Field(default=None, ge=0)
    student_limit: int | None = None
    verification_limit: int | None = None
    features: list[str] | None = None
    is_active: bool | None = None


@router.patch("/billing/plans/{plan_id}")
def update_plan(
    plan_id: str,
    payload: PlanUpdate,
    admin: User = Depends(require_platform_roles({"super_admin", "finance_officer"})),
    db: Session = Depends(get_db),
):
    plan = db.get(SubscriptionPlan, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found.")
    data = payload.model_dump(exclude_unset=True)
    if "features" in data:
        plan.features_json = data.pop("features")
    for k, v in data.items():
        setattr(plan, k, v)
    db.commit()
    return {"id": plan.id, "code": plan.code, "price_amount": plan.price_amount, "is_active": plan.is_active}


@router.get("/billing/payments/{payment_id}/invoice-pdf")
def download_invoice_pdf(payment_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = db.get(Payment, payment_id)
    if not p or (p.user_id != user.id and user.role not in {"super_admin", "finance_officer"}):
        raise HTTPException(status_code=404, detail="Invoice not found.")
    from app.services.storage import storage

    pdf_bytes = generate_simple_document_pdf(
        title=f"EDUVAULT Official Invoice — {p.invoice_number}",
        subtitle=f"Payment Status: {p.status.upper()}",
        rows=[
            ("Invoice Number", p.invoice_number),
            ("Purpose", p.purpose),
            ("Amount", f"{p.currency} {p.amount:.2f}"),
            ("Gateway & Reference", f"{p.provider.upper()} • {p.provider_reference}"),
            ("Paid At", p.paid_at.isoformat() if p.paid_at else "Pending"),
        ],
    )
    storage.save_bytes(f"invoices/{p.invoice_number}.pdf", pdf_bytes, content_type="application/pdf")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{p.invoice_number}.pdf"'},
    )


@router.post("/billing/payments/{payment_id}/refund")
def refund_payment(
    payment_id: str,
    admin: User = Depends(require_platform_roles({"super_admin", "finance_officer"})),
    db: Session = Depends(get_db),
):
    p = db.get(Payment, payment_id)
    if not p or p.status != "succeeded":
        raise HTTPException(status_code=400, detail="Only succeeded payments can be refunded.")
    p.status = "refunded"
    if p.subscription_id:
        sub = db.get(Subscription, p.subscription_id)
        if sub:
            sub.status = "cancelled"
    record_audit_log(db, action="payment.refunded", resource_type="payment", resource_id=p.id, actor_user_id=admin.id)
    db.commit()
    return _serialize_payment(p)


@router.get("/analytics/institution/{institution_id}")
def institution_analytics(
    institution_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(
        db, user, institution_id, allowed_roles={"institution_admin", "exam_officer", "registrar"}
    )
    total_students = db.query(func.count(Student.id)).filter(Student.institution_id == institution_id).scalar() or 0
    total_departments = db.query(func.count(Department.id)).filter(Department.institution_id == institution_id).scalar() or 0
    status_counts = dict(
        db.query(AcademicResult.status, func.count(AcademicResult.id))
        .filter(AcademicResult.institution_id == institution_id)
        .group_by(AcademicResult.status)
        .all()
    )
    published_results = status_counts.get("published", 0)
    pending_results = sum(c for st, c in status_counts.items() if st != "published")
    transcripts_issued = db.query(func.count(Credential.id)).filter(Credential.institution_id == institution_id).scalar() or 0
    pending_transcript_reqs = (
        db.query(func.count(TranscriptRequest.id))
        .filter(TranscriptRequest.institution_id == institution_id, TranscriptRequest.status == "pending")
        .scalar()
        or 0
    )
    verification_reqs = (
        db.query(func.count(VerificationRequest.id)).filter(VerificationRequest.institution_id == institution_id).scalar() or 0
    )

    grade_dist_rows = (
        db.query(AcademicResult.grade, func.count(AcademicResult.id))
        .filter(AcademicResult.institution_id == institution_id, AcademicResult.status == "published")
        .group_by(AcademicResult.grade)
        .all()
    )
    return {
        "total_students": total_students,
        "total_departments": total_departments,
        "published_results": published_results,
        "pending_results": pending_results,
        "draft_results": status_counts.get("draft", 0),
        "submitted_results": status_counts.get("submitted", 0),
        "exam_officer_approved_results": status_counts.get("exam_officer_approved", 0),
        "registrar_approved_results": status_counts.get("registrar_approved", 0),
        "rejected_results": status_counts.get("rejected", 0),
        "transcripts_issued": transcripts_issued,
        "pending_transcript_requests": pending_transcript_reqs,
        "verification_requests": verification_reqs,
        "grade_distribution": [{"grade": g, "count": c} for g, c in grade_dist_rows],
    }


@router.get("/analytics/platform")
def platform_analytics(
    admin: User = Depends(require_platform_roles({"super_admin", "finance_officer", "security_admin"})),
    db: Session = Depends(get_db),
):
    total_institutions = db.query(func.count(Institution.id)).scalar() or 0
    approved_institutions = db.query(func.count(Institution.id)).filter(Institution.status == "approved").scalar() or 0
    pending_institutions = db.query(func.count(Institution.id)).filter(Institution.status == "pending").scalar() or 0
    total_students = db.query(func.count(Student.id)).scalar() or 0
    total_users = db.query(func.count(User.id)).scalar() or 0
    total_credentials = db.query(func.count(Credential.id)).scalar() or 0
    total_verifications = db.query(func.count(VerificationRequest.id)).scalar() or 0
    total_revenue = (
        db.query(func.coalesce(func.sum(Payment.amount), 0.0)).filter(Payment.status == "succeeded").scalar() or 0.0
    )
    active_subs = db.query(func.count(Subscription.id)).filter(Subscription.status == "active").scalar() or 0
    return {
        "total_institutions": total_institutions,
        "approved_institutions": approved_institutions,
        "pending_institutions": pending_institutions,
        "total_students": total_students,
        "total_users": total_users,
        "total_credentials_issued": total_credentials,
        "total_verification_requests": total_verifications,
        "total_revenue_usd": round(float(total_revenue), 2),
        "active_subscriptions": active_subs,
    }


@router.get("/admin/audit-logs")
def get_audit_logs(
    limit: int = 100,
    admin: User = Depends(require_platform_roles({"super_admin", "security_admin"})),
    db: Session = Depends(get_db),
):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 500)).all()
    return [
        {
            "id": l.id,
            "actor_user_id": l.actor_user_id,
            "institution_id": l.institution_id,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "ip_address": l.ip_address,
            "details": l.details_json,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]


@router.get("/support/tickets")
def list_tickets(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(SupportTicket)
    if user.role not in {"super_admin", "support_officer"}:
        q = q.filter(SupportTicket.user_id == user.id)
    return [
        {
            "id": t.id,
            "subject": t.subject,
            "description": t.description,
            "priority": t.priority,
            "status": t.status,
            "created_at": t.created_at.isoformat() if t.created_at else None,
        }
        for t in q.order_by(SupportTicket.created_at.desc()).all()
    ]


@router.post("/support/tickets", status_code=status.HTTP_201_CREATED)
def create_ticket(payload: TicketCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    t = SupportTicket(
        user_id=user.id,
        institution_id=payload.institution_id,
        subject=payload.subject.strip(),
        description=payload.description.strip(),
        priority=payload.priority,
    )
    db.add(t)
    db.commit()
    return {"id": t.id, "subject": t.subject, "status": t.status}


@router.get("/admin/settings/{key}")
def get_setting(key: str, db: Session = Depends(get_db)):
    s = db.get(PlatformSetting, key)
    return {"key": key, "value_json": s.value_json if s else {}}


@router.put("/admin/settings/{key}")
def update_setting(
    key: str,
    payload: SettingUpdate,
    admin: User = Depends(require_platform_roles({"super_admin"})),
    db: Session = Depends(get_db),
):
    s = db.get(PlatformSetting, key)
    if s:
        s.value_json = payload.value_json
        s.updated_by = admin.id
    else:
        s = PlatformSetting(key=key, value_json=payload.value_json, updated_by=admin.id)
        db.add(s)
    db.commit()
    return {"key": s.key, "value_json": s.value_json}
