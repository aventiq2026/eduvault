import secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from app.api.v1.portals import _build_student_academic_summary
from app.core.audit import notify_user, record_audit_log
from app.core.config import settings
from app.core.crypto import blockchain_anchor, canonical_json_hash, sha256_bytes, sign_hash, verify_signature
from app.core.database import get_db
from app.core.deps import assert_institution_access, get_client_ip, get_current_user, require_platform_roles
from app.core.security import create_scoped_token, decode_scoped_token
from app.models.academic import GuardianLink, Student
from app.models.credential import (
    Credential,
    Organization,
    ShareLink,
    StudentVerificationPin,
    TranscriptRequest,
    VerificationRequest,
)
from app.models.institution import Institution, InstitutionSigningKey
from app.models.user import AuditLog, InstitutionMembership, User
from app.services.billing_service import create_checkout
from app.services.currency import currency_for_country, localize_usd_amount
from app.services.pdf_transcript import generate_simple_document_pdf, generate_transcript_pdf
from app.services.storage import storage

router = APIRouter(tags=["Transcripts, Credentials & Verification"])


class TranscriptRequestCreate(BaseModel):
    student_id: str
    transcript_type: str = Field(default="official", pattern="^(unofficial|official|interim|final|transfer|consolidated)$")
    recipient_name: str | None = None
    recipient_email: EmailStr | None = None
    delivery_method: str = Field(default="download", pattern="^(download|institution_digital|physical)$")
    purpose: str = "Official Academic Transcript"


class CredentialRevokePayload(BaseModel):
    reason: str = Field(min_length=5, max_length=500)


class ShareLinkCreate(BaseModel):
    credential_id: str
    recipient_email: EmailStr | None = None
    recipient_org: str | None = None
    expires_in_hours: int | None = Field(default=72, ge=1, le=2160)
    max_views: int | None = Field(default=None, ge=1, le=100)
    allow_download: bool = True
    period_ids: list[str] | None = None


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    org_type: str = Field(default="employer", pattern="^(employer|university|scholarship|government|licensing|evaluation)$")
    country: str
    website: str | None = None
    official_email: EmailStr
    registration_number: str | None = None


class VerificationRequestCreate(BaseModel):
    organization_id: str
    verification_code: str = Field(min_length=4, max_length=60)
    purpose: str = "Employment Academic Verification"


class ConsentDecisionPayload(BaseModel):
    decision: str = Field(pattern="^(approved|denied)$")


class VerificationCompletePayload(BaseModel):
    verification_status: str = Field(pattern="^(verified|discrepancy|revoked|rejected)$")
    notes: str | None = None


@router.post("/transcripts/requests", status_code=status.HTTP_201_CREATED)
def create_transcript_request(
    payload: TranscriptRequestCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stu = db.get(Student, payload.student_id)
    if not stu:
        raise HTTPException(status_code=404, detail="Student not found.")
    if stu.user_id != user.id and user.role != "super_admin":
        assert_institution_access(db, user, stu.institution_id, allowed_roles={"institution_admin", "registrar"})
    if payload.transcript_type == "transfer" and stu.status in {"withdrawn", "suspended"}:
        raise HTTPException(
            status_code=400,
            detail=f"Transfer transcripts require active or officially transferred standing (current status: {stu.status}).",
        )

    inst = db.get(Institution, stu.institution_id)
    fee = _transcript_fee(inst, payload.transcript_type)
    req = TranscriptRequest(
        institution_id=stu.institution_id,
        student_id=stu.id,
        transcript_type=payload.transcript_type,
        recipient_name=payload.recipient_name,
        recipient_email=payload.recipient_email,
        delivery_method=payload.delivery_method,
        purpose=payload.purpose,
        fee_amount=fee,
        currency=inst.currency if inst else "USD",
        payment_status="not_required" if fee == 0 else "pending",
        status="pending",
    )
    db.add(req)
    record_audit_log(
        db,
        action="transcript.request_created",
        resource_type="transcript_request",
        resource_id=stu.id,
        actor_user_id=user.id,
        institution_id=stu.institution_id,
    )
    db.commit()
    return {
        "id": req.id,
        "student_id": req.student_id,
        "institution_id": req.institution_id,
        "transcript_type": req.transcript_type,
        "fee_amount": req.fee_amount,
        "currency": req.currency,
        "payment_status": req.payment_status,
        "status": req.status,
    }


DEFAULT_TRANSCRIPT_FEES = {
    "unofficial": 0.0,
    "interim": 0.0,
    "consolidated": 0.0,
    "official": 15.0,
    "final": 15.0,
    "transfer": 15.0,
}


def _transcript_fee(inst: Institution | None, transcript_type: str) -> float:
    """Institutions configure fees in settings_json['transcript_fees']; otherwise platform defaults localized to institution currency apply."""
    configured = ((inst.settings_json or {}).get("transcript_fees") if inst else None) or {}
    if transcript_type in configured:
        try:
            return max(0.0, float(configured[transcript_type]))
        except (TypeError, ValueError):
            return 0.0
    base_usd = DEFAULT_TRANSCRIPT_FEES.get(transcript_type, 0.0)
    if base_usd <= 0:
        return 0.0
    inst_curr = (inst.currency if inst else "USD") or "USD"
    loc_amt, _ = localize_usd_amount(base_usd, inst_curr)
    return max(0.0, float(loc_amt))


class TranscriptPayPayload(BaseModel):
    provider: str | None = None


class TranscriptDecisionPayload(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


@router.post("/transcripts/requests/{request_id}/pay")
def pay_transcript_fee(
    request_id: str,
    payload: TranscriptPayPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tr = db.get(TranscriptRequest, request_id)
    if not tr:
        raise HTTPException(status_code=404, detail="Transcript request not found.")
    stu = db.get(Student, tr.student_id)
    if not stu or stu.user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the requesting student can pay this fee.")
    if tr.payment_status != "pending":
        raise HTTPException(status_code=400, detail=f"No payment due (status: {tr.payment_status}).")
    inst = db.get(Institution, tr.institution_id)
    payout_cfg = ((inst.settings_json or {}).get("payout") or {}) if inst else {}
    return create_checkout(
        db,
        user=user,
        amount=tr.fee_amount,
        currency=tr.currency,
        purpose=f"Transcript fee ({tr.transcript_type})",
        metadata={"transcript_request_id": tr.id},
        country=inst.country if inst else None,
        provider=payload.provider,
        institution_id=tr.institution_id,
        split_config=payout_cfg or {"platform_fee_percent": settings.DEFAULT_TRANSCRIPT_PLATFORM_FEE_PERCENT},
    )


@router.post("/transcripts/requests/{request_id}/waive-fee")
def waive_transcript_fee(
    request_id: str,
    payload: TranscriptDecisionPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tr = db.get(TranscriptRequest, request_id)
    if not tr:
        raise HTTPException(status_code=404, detail="Transcript request not found.")
    assert_institution_access(db, user, tr.institution_id, allowed_roles={"institution_admin", "registrar"})
    if tr.payment_status != "pending":
        raise HTTPException(status_code=400, detail="Fee is not pending.")
    tr.payment_status = "waived"
    tr.notes = f"Fee waived: {payload.reason}"
    record_audit_log(
        db,
        action="transcript.fee_waived",
        resource_type="transcript_request",
        resource_id=tr.id,
        actor_user_id=user.id,
        institution_id=tr.institution_id,
        details={"reason": payload.reason, "amount": tr.fee_amount},
    )
    db.commit()
    return {"id": tr.id, "payment_status": tr.payment_status}


@router.post("/transcripts/requests/{request_id}/reject")
def reject_transcript_request(
    request_id: str,
    payload: TranscriptDecisionPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tr = db.get(TranscriptRequest, request_id)
    if not tr:
        raise HTTPException(status_code=404, detail="Transcript request not found.")
    assert_institution_access(db, user, tr.institution_id, allowed_roles={"institution_admin", "registrar"})
    if tr.status not in {"pending", "in_review"}:
        raise HTTPException(status_code=400, detail="Only pending requests can be rejected.")
    tr.status = "rejected"
    tr.notes = payload.reason
    stu = db.get(Student, tr.student_id)
    if stu and stu.user_id:
        notify_user(
            db,
            user_id=stu.user_id,
            title="Transcript Request Rejected",
            message=f"Your {tr.transcript_type} transcript request was rejected: {payload.reason}",
            category="transcript",
        )
    record_audit_log(
        db,
        action="transcript.request_rejected",
        resource_type="transcript_request",
        resource_id=tr.id,
        actor_user_id=user.id,
        institution_id=tr.institution_id,
        details={"reason": payload.reason},
    )
    db.commit()
    return {"id": tr.id, "status": tr.status}


@router.get("/transcripts/requests")
def list_transcript_requests(
    institution_id: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(TranscriptRequest)
    if institution_id:
        assert_institution_access(
            db, user, institution_id, allowed_roles={"institution_admin", "exam_officer", "registrar"}
        )
        q = q.filter(TranscriptRequest.institution_id == institution_id)
    elif user.role != "super_admin":
        student_ids = [s.id for s in db.query(Student.id).filter(Student.user_id == user.id).all()]
        q = q.filter(TranscriptRequest.student_id.in_(student_ids)) if student_ids else q.filter(False)

    items = q.order_by(TranscriptRequest.created_at.desc()).all()
    out = []
    for r in items:
        stu = db.get(Student, r.student_id)
        cred = db.get(Credential, r.credential_id) if r.credential_id else None
        out.append(
            {
                "id": r.id,
                "institution_id": r.institution_id,
                "student_id": r.student_id,
                "student_name": stu.full_name if stu else None,
                "student_number": stu.student_number if stu else None,
                "transcript_type": r.transcript_type,
                "recipient_name": r.recipient_name,
                "recipient_email": r.recipient_email,
                "delivery_method": r.delivery_method,
                "purpose": r.purpose,
                "fee_amount": r.fee_amount,
                "currency": r.currency,
                "payment_status": r.payment_status,
                "status": r.status,
                "credential_id": r.credential_id,
                "verification_code": cred.verification_code if cred else None,
                "document_ref": cred.document_ref if cred else None,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
        )
    return out


@router.post("/transcripts/requests/{request_id}/issue")
def issue_transcript_credential(
    request_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tr = db.get(TranscriptRequest, request_id)
    if not tr:
        raise HTTPException(status_code=404, detail="Transcript request not found.")
    assert_institution_access(db, user, tr.institution_id, allowed_roles={"institution_admin", "registrar"})
    if tr.status not in {"pending", "in_review", "approved"}:
        raise HTTPException(status_code=400, detail=f"Request cannot be issued from status '{tr.status}'.")
    if tr.payment_status not in {"paid", "not_required", "waived"}:
        raise HTTPException(
            status_code=402,
            detail="Transcript fee has not been paid. The student must pay, or an authorized officer must waive the fee.",
        )

    inst = db.get(Institution, tr.institution_id)
    if not inst or inst.status != "approved":
        raise HTTPException(status_code=403, detail="Institution must be approved before issuing official transcripts.")

    signing_key = (
        db.query(InstitutionSigningKey)
        .filter(InstitutionSigningKey.institution_id == inst.id, InstitutionSigningKey.is_active.is_(True))
        .first()
    )
    if not signing_key:
        raise HTTPException(status_code=500, detail="Institution signing key is missing.")

    stu = db.get(Student, tr.student_id)
    if not stu:
        raise HTTPException(status_code=404, detail="Student record missing.")
    if tr.transcript_type == "transfer" and stu.status in {"withdrawn", "suspended"}:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot issue an official transfer transcript for a {stu.status} student record.",
        )

    academic_data = _build_student_academic_summary(db, stu)
    issued_at = datetime.now(timezone.utc)
    doc_ref = f"EDV-TR-{issued_at.strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"
    verif_code = f"VRF-{secrets.token_hex(5).upper()}"

    canonical_payload = {
        "document_ref": doc_ref,
        "verification_code": verif_code,
        "transcript_type": tr.transcript_type,
        "issued_at": issued_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "institution": academic_data["institution"],
        "student": academic_data["student"],
        "summary": academic_data["summary"],
        "periods": academic_data["periods"],
    }
    doc_hash = canonical_json_hash(canonical_payload)
    sig_b64 = sign_hash(doc_hash, signing_key.encrypted_private_key)

    verification_url = f"{settings.FRONTEND_URL}/verify/{verif_code}"
    template_style = str((inst.settings_json or {}).get("transcript_template", "international"))
    pdf_bytes = generate_transcript_pdf(
        payload=canonical_payload,
        verification_url=verification_url,
        document_ref=doc_ref,
        verification_code=verif_code,
        document_hash=doc_hash,
        template_style=template_style,
        signing_key_id=signing_key.key_id,
    )
    pdf_storage_ref = storage.save_bytes(f"transcripts/{doc_ref}.pdf", pdf_bytes, content_type="application/pdf")
    pdf_sha256 = sha256_bytes(pdf_bytes)
    chain_tx = blockchain_anchor.anchor_credential(verif_code, doc_hash)

    cred = Credential(
        institution_id=inst.id,
        student_id=stu.id,
        credential_type="transcript",
        document_ref=doc_ref,
        verification_code=verif_code,
        payload_json=canonical_payload,
        document_hash=doc_hash,
        pdf_sha256=pdf_sha256,
        signature_b64=sig_b64,
        signing_key_id=signing_key.key_id,
        pdf_storage_path=pdf_storage_ref,
        version=1,
        status="valid",
        issued_by=user.id,
        issued_at=issued_at,
        blockchain_tx_ref=chain_tx,
    )
    db.add(cred)
    db.flush()

    tr.credential_id = cred.id
    tr.status = "generated"

    if stu.user_id:
        notify_user(
            db,
            user_id=stu.user_id,
            title="Official Transcript Issued",
            message=f"Your {tr.transcript_type} transcript ({doc_ref}) has been digitally signed and is ready.",
            category="transcript",
            metadata={"credential_id": cred.id, "verification_code": verif_code},
        )

    record_audit_log(
        db,
        action="credential.issued",
        resource_type="credential",
        resource_id=cred.id,
        actor_user_id=user.id,
        institution_id=inst.id,
        details={"document_ref": doc_ref, "verification_code": verif_code},
    )
    db.commit()
    return {
        "credential_id": cred.id,
        "document_ref": cred.document_ref,
        "verification_code": cred.verification_code,
        "document_hash": cred.document_hash,
        "pdf_sha256": cred.pdf_sha256,
        "signing_key_id": cred.signing_key_id,
        "status": cred.status,
    }


@router.post("/transcripts/issue-direct", status_code=status.HTTP_201_CREATED)
def issue_transcript_directly_by_admin(
    payload: TranscriptRequestCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Allow an Institution Admin or Registrar to directly generate and digitally sign a student's transcript."""
    stu = db.get(Student, payload.student_id)
    if not stu:
        raise HTTPException(status_code=404, detail="Student not found.")
    assert_institution_access(db, user, stu.institution_id, allowed_roles={"institution_admin", "registrar"})

    inst = db.get(Institution, stu.institution_id)
    fee = _transcript_fee(inst, payload.transcript_type)
    req = TranscriptRequest(
        institution_id=stu.institution_id,
        student_id=stu.id,
        transcript_type=payload.transcript_type,
        recipient_name=payload.recipient_name,
        recipient_email=payload.recipient_email,
        delivery_method=payload.delivery_method,
        purpose=payload.purpose,
        fee_amount=fee,
        currency=inst.currency if inst else "USD",
        payment_status="not_required" if fee == 0 else "waived",
        notes="Issued directly by institutional registry",
        status="pending",
    )
    db.add(req)
    db.flush()
    return issue_transcript_credential(request_id=req.id, user=user, db=db)


@router.get("/credentials")
def list_credentials(
    institution_id: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Credential)
    if institution_id:
        assert_institution_access(
            db, user, institution_id, allowed_roles={"institution_admin", "exam_officer", "registrar"}
        )
        q = q.filter(Credential.institution_id == institution_id)
    elif user.role != "super_admin":
        student_ids = [s.id for s in db.query(Student.id).filter(Student.user_id == user.id).all()]
        q = q.filter(Credential.student_id.in_(student_ids)) if student_ids else q.filter(False)

    items = q.order_by(Credential.issued_at.desc()).all()
    return [
        {
            "id": c.id,
            "institution_id": c.institution_id,
            "student_id": c.student_id,
            "credential_type": c.credential_type,
            "document_ref": c.document_ref,
            "verification_code": c.verification_code,
            "document_hash": c.document_hash,
            "status": c.status,
            "revocation_reason": c.revocation_reason,
            "version": c.version,
            "issued_at": c.issued_at.isoformat() if c.issued_at else None,
        }
        for c in items
    ]


def _share_link_is_usable(link: ShareLink | None) -> tuple[bool, str]:
    if not link or link.is_revoked:
        return False, "Share link is invalid or has been revoked."
    now = datetime.now(timezone.utc)
    if link.expires_at:
        exp = link.expires_at if link.expires_at.tzinfo else link.expires_at.replace(tzinfo=timezone.utc)
        if exp < now:
            return False, "This share link has expired."
    return True, ""


def _user_can_access_credential(db: Session, user: User, cred: Credential) -> bool:
    if user.role == "super_admin":
        return True
    stu = db.get(Student, cred.student_id)
    if stu and stu.user_id == user.id:
        return True
    membership = (
        db.query(InstitutionMembership)
        .filter(
            InstitutionMembership.user_id == user.id,
            InstitutionMembership.institution_id == cred.institution_id,
            InstitutionMembership.is_active.is_(True),
            InstitutionMembership.role.in_(["institution_admin", "registrar", "exam_officer"]),
        )
        .first()
    )
    if membership:
        return True
    if stu:
        link = (
            db.query(GuardianLink)
            .filter(
                GuardianLink.student_id == stu.id,
                GuardianLink.guardian_user_id == user.id,
                GuardianLink.status == "active",
                GuardianLink.can_download_reports.is_(True),
            )
            .first()
        )
        if link:
            return True
    return False


@router.post("/credentials/{credential_id}/download-link")
def create_credential_download_link(
    credential_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Issue a 5-minute signed download URL for an authorized user (holder, institution staff, permitted guardian)."""
    cred = db.get(Credential, credential_id)
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found.")
    if not _user_can_access_credential(db, user, cred):
        raise HTTPException(status_code=403, detail="You are not authorized to download this credential.")
    token = create_scoped_token("credential_download", cred.id, user.id, minutes=5)
    record_audit_log(
        db,
        action="credential.download_link_issued",
        resource_type="credential",
        resource_id=cred.id,
        actor_user_id=user.id,
        institution_id=cred.institution_id,
    )
    db.commit()
    return {"url": f"{settings.API_V1_PREFIX}/credentials/{cred.id}/pdf?dl={token}", "expires_in": 300}


@router.get("/credentials/{credential_id}/pdf")
def download_credential_pdf(
    credential_id: str,
    request: Request,
    dl: str | None = None,
    share_token: str | None = None,
    db: Session = Depends(get_db),
):
    """Download requires EITHER a short-lived signed download token OR a valid student share token."""
    cred = db.get(Credential, credential_id)
    if not cred or not cred.pdf_storage_path:
        raise HTTPException(status_code=404, detail="Credential PDF not found.")

    actor_id: str | None = None
    if dl:
        try:
            payload = decode_scoped_token(dl, "credential_download", cred.id)
            actor_id = payload.get("sub")
        except Exception:
            raise HTTPException(status_code=401, detail="Download link is invalid or has expired.")
    elif share_token:
        link = db.query(ShareLink).filter(ShareLink.token == share_token, ShareLink.credential_id == credential_id).first()
        ok, reason = _share_link_is_usable(link)
        if not ok:
            raise HTTPException(status_code=403, detail=reason)
        if not link.allow_download:
            raise HTTPException(status_code=403, detail="Share link does not permit download.")
    else:
        raise HTTPException(status_code=401, detail="Authorization is required to download this document.")

    if not storage.exists(cred.pdf_storage_path):
        raise HTTPException(status_code=404, detail="Stored PDF file is unavailable.")
    pdf_bytes = storage.read_bytes(cred.pdf_storage_path)
    record_audit_log(
        db,
        action="credential.pdf_downloaded",
        resource_type="credential",
        resource_id=cred.id,
        actor_user_id=actor_id,
        institution_id=cred.institution_id,
        ip_address=get_client_ip(request),
        details={"via": "signed_link" if dl else "share_token"},
    )
    db.commit()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{cred.document_ref}.pdf"'},
    )


@router.post("/credentials/{credential_id}/revoke")
def revoke_credential(
    credential_id: str,
    payload: CredentialRevokePayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cred = db.get(Credential, credential_id)
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found.")
    assert_institution_access(db, user, cred.institution_id, allowed_roles={"institution_admin", "registrar"})
    cred.status = "revoked"
    cred.revocation_reason = payload.reason
    cred.revoked_at = datetime.now(timezone.utc)
    record_audit_log(
        db,
        action="credential.revoked",
        resource_type="credential",
        resource_id=cred.id,
        actor_user_id=user.id,
        institution_id=cred.institution_id,
        details={"reason": payload.reason},
    )
    db.commit()
    return {"id": cred.id, "status": cred.status, "revocation_reason": cred.revocation_reason}


@router.post("/shares", status_code=status.HTTP_201_CREATED)
def create_share_link(
    payload: ShareLinkCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cred = db.get(Credential, payload.credential_id)
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found.")
    stu = db.get(Student, cred.student_id)
    if not stu or stu.user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the credential holder can create sharing links.")

    expires_at = (
        datetime.now(timezone.utc) + timedelta(hours=payload.expires_in_hours)
        if payload.expires_in_hours
        else None
    )
    link = ShareLink(
        student_id=stu.id,
        credential_id=cred.id,
        token=f"shr_{secrets.token_urlsafe(24)}",
        scope_json={"period_ids": payload.period_ids} if payload.period_ids else {},
        recipient_email=payload.recipient_email,
        recipient_org=payload.recipient_org,
        expires_at=expires_at,
        max_views=payload.max_views,
        allow_download=payload.allow_download,
    )
    db.add(link)
    record_audit_log(
        db,
        action="share.created",
        resource_type="share_link",
        resource_id=cred.id,
        actor_user_id=user.id,
        institution_id=cred.institution_id,
    )
    db.commit()
    return {
        "id": link.id,
        "token": link.token,
        "share_url": f"{settings.FRONTEND_URL}/shared/{link.token}",
        "expires_at": link.expires_at.isoformat() if link.expires_at else None,
        "max_views": link.max_views,
        "allow_download": link.allow_download,
    }


@router.get("/shares")
def list_share_links(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    student_ids = [s.id for s in db.query(Student.id).filter(Student.user_id == user.id).all()]
    if not student_ids:
        return []
    links = db.query(ShareLink).filter(ShareLink.student_id.in_(student_ids)).order_by(ShareLink.created_at.desc()).all()
    return [
        {
            "id": l.id,
            "credential_id": l.credential_id,
            "token": l.token,
            "recipient_email": l.recipient_email,
            "recipient_org": l.recipient_org,
            "expires_at": l.expires_at.isoformat() if l.expires_at else None,
            "max_views": l.max_views,
            "view_count": l.view_count,
            "allow_download": l.allow_download,
            "is_revoked": l.is_revoked,
        }
        for l in links
    ]


@router.delete("/shares/{share_id}")
def revoke_share_link(share_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    link = db.get(ShareLink, share_id)
    if not link:
        raise HTTPException(status_code=404, detail="Share link not found.")
    stu = db.get(Student, link.student_id)
    if not stu or stu.user_id != user.id:
        raise HTTPException(status_code=403, detail="Not authorized to revoke this share link.")
    link.is_revoked = True
    db.commit()
    return {"id": link.id, "is_revoked": True}


@router.get("/public/share/{token}")
def access_shared_credential(token: str, request: Request, db: Session = Depends(get_db)):
    link = db.query(ShareLink).filter(ShareLink.token == token).first()
    if not link or link.is_revoked:
        raise HTTPException(status_code=404, detail="Share link is invalid or has been revoked.")
    now = datetime.now(timezone.utc)
    if link.expires_at:
        exp = link.expires_at if link.expires_at.tzinfo else link.expires_at.replace(tzinfo=timezone.utc)
        if exp < now:
            raise HTTPException(status_code=410, detail="This share link has expired.")
    if link.max_views is not None and link.view_count >= link.max_views:
        raise HTTPException(status_code=410, detail="This share link has reached its maximum view limit.")

    cred = db.get(Credential, link.credential_id)
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found.")

    link.view_count += 1
    record_audit_log(
        db,
        action="share.accessed",
        resource_type="share_link",
        resource_id=link.id,
        institution_id=cred.institution_id,
        ip_address=get_client_ip(request),
    )
    db.commit()

    shared_payload = dict(cred.payload_json or {})
    allowed_periods = (link.scope_json or {}).get("period_ids")
    if allowed_periods:
        shared_payload["periods"] = [
            p for p in shared_payload.get("periods", []) if p.get("period_id") in set(allowed_periods)
        ]

    return {
        "credential_id": cred.id,
        "document_ref": cred.document_ref,
        "verification_code": cred.verification_code,
        "status": cred.status,
        "allow_download": link.allow_download,
        "scoped": bool(allowed_periods),
        "payload": shared_payload,
    }


@router.get("/shares/{share_id}/logs")
def get_share_access_logs(share_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    link = db.get(ShareLink, share_id)
    if not link:
        raise HTTPException(status_code=404, detail="Share link not found.")
    stu = db.get(Student, link.student_id)
    if not stu or stu.user_id != user.id:
        raise HTTPException(status_code=403, detail="Unauthorized.")
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.resource_type == "share_link", AuditLog.resource_id == share_id)
        .order_by(AuditLog.created_at.desc())
        .all()
    )
    return [
        {"id": l.id, "action": l.action, "ip_address": l.ip_address, "created_at": l.created_at.isoformat()}
        for l in logs
    ]


@router.get("/transcripts/requests/{request_id}/preview")
def preview_transcript_request(request_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tr = db.get(TranscriptRequest, request_id)
    if not tr:
        raise HTTPException(status_code=404, detail="Transcript request not found.")
    stu = db.get(Student, tr.student_id)
    if not stu:
        raise HTTPException(status_code=404, detail="Student not found.")
    if stu.user_id != user.id and user.role != "super_admin":
        assert_institution_access(db, user, tr.institution_id, allowed_roles={"institution_admin", "registrar", "exam_officer"})
    return _build_student_academic_summary(db, stu)


@router.get("/verifications/requests/{request_id}/report-pdf")
def download_verification_report_pdf(request_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    vr = db.get(VerificationRequest, request_id)
    if not vr:
        raise HTTPException(status_code=404, detail="Verification request not found.")
    org = db.get(Organization, vr.organization_id)
    if user.role != "super_admin" and (not org or org.owner_user_id != user.id):
        assert_institution_access(db, user, vr.institution_id, allowed_roles={"institution_admin", "registrar"})
    if vr.consent_status != "approved":
        raise HTTPException(status_code=403, detail="Candidate consent has not been granted.")

    inst = db.get(Institution, vr.institution_id)
    rep = vr.report_json or {}
    pdf_bytes = generate_simple_document_pdf(
        title="EDUVAULT Official Academic Verification Report",
        subtitle=f"Request ID: {vr.id}",
        rows=[
            ("Requesting Organization", org.name if org else "N/A"),
            ("Issuing Institution", inst.name if inst else "N/A"),
            ("Document Reference", str(rep.get("document_ref", "N/A"))),
            ("Candidate Consent", vr.consent_status.upper()),
            ("Verification Status", vr.verification_status.upper()),
            ("Cryptographic Outcome", str(rep.get("outcome", "PENDING"))),
            ("Registrar Notes", str(rep.get("institution_officer_notes") or "Verified")),
        ],
    )
    storage.save_bytes(f"reports/verif_{vr.id}.pdf", pdf_bytes, content_type="application/pdf")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="verification_report_{vr.id[:8]}.pdf"'},
    )


def _evaluate_credential_authenticity(db: Session, cred: Credential | None) -> dict:
    if not cred:
        return {
            "outcome": "NOT_FOUND",
            "valid": False,
            "message": "No credential matching this verification identifier was found.",
        }

    inst = db.get(Institution, cred.institution_id)
    if not inst or inst.status != "approved":
        return {
            "outcome": "INSTITUTION_NOT_RECOGNIZED",
            "valid": False,
            "message": "The issuing institution is not currently recognized or active on EDUVAULT.",
            "document_ref": cred.document_ref,
        }

    key = db.query(InstitutionSigningKey).filter(InstitutionSigningKey.key_id == cred.signing_key_id).first()
    recomputed_hash = canonical_json_hash(cred.payload_json)
    if recomputed_hash != cred.document_hash:
        return {
            "outcome": "DOCUMENT_ALTERED",
            "valid": False,
            "message": "Cryptographic hash mismatch: credential data appears altered.",
            "document_ref": cred.document_ref,
        }

    if not key or not verify_signature(cred.document_hash, cred.signature_b64, key.public_key_pem):
        return {
            "outcome": "INVALID_SIGNATURE",
            "valid": False,
            "message": "Digital signature verification failed.",
            "document_ref": cred.document_ref,
        }

    if cred.status == "revoked":
        return {
            "outcome": "AUTHENTIC_BUT_REVOKED",
            "valid": False,
            "message": f"This document was authentically issued by {inst.name} but has been revoked.",
            "document_ref": cred.document_ref,
            "institution_name": inst.name,
            "revocation_reason": cred.revocation_reason,
            "revoked_at": cred.revoked_at.isoformat() if cred.revoked_at else None,
        }

    # Privacy-preserving public verification response (no full grades/PII exposed publicly)
    student_info = cred.payload_json.get("student", {})
    summary_info = cred.payload_json.get("summary", {})
    return {
        "outcome": "AUTHENTIC_AND_VALID",
        "valid": True,
        "message": f"Authentic digital academic credential signed by {inst.name}.",
        "document_ref": cred.document_ref,
        "verification_code": cred.verification_code,
        "credential_type": cred.credential_type,
        "institution_name": inst.name,
        "institution_country": inst.country,
        "holder_name": student_info.get("full_name"),
        "programme": student_info.get("programme"),
        "standing": summary_info.get("standing"),
        "issued_at": cred.issued_at.isoformat() if cred.issued_at else None,
        "document_hash": cred.document_hash,
        "signing_key_id": cred.signing_key_id,
    }


class VerificationPinPurchasePayload(BaseModel):
    student_id: str
    credential_id: str | None = None
    purpose: str = Field(default="Employer / School Quick Verification", max_length=120)
    max_uses: int = Field(default=5, ge=1, le=20)
    provider: str | None = None


def _evaluate_verification_pin(db: Session, pin: StudentVerificationPin | None) -> dict:
    if not pin:
        return {
            "outcome": "PIN_NOT_FOUND",
            "valid": False,
            "message": "No verification PIN matches this code.",
        }
    if pin.payment_status != "paid" or not pin.is_active:
        return {
            "outcome": "PIN_UNPAID",
            "valid": False,
            "message": "This verification PIN has not been paid for or activated.",
        }
    now = datetime.now(timezone.utc)
    exp = pin.expires_at.replace(tzinfo=timezone.utc) if pin.expires_at and pin.expires_at.tzinfo is None else pin.expires_at
    if exp and exp < now:
        return {
            "outcome": "PIN_EXPIRED",
            "valid": False,
            "message": "This verification PIN has expired.",
        }
    if pin.uses_count >= pin.max_uses:
        return {
            "outcome": "PIN_EXHAUSTED",
            "valid": False,
            "message": f"This verification PIN has reached its maximum of {pin.max_uses} uses.",
        }

    stu = db.get(Student, pin.student_id)
    if not stu or stu.status != "graduated":
        return {
            "outcome": "NOT_GRADUATED",
            "valid": False,
            "message": "Student graduation status could not be confirmed.",
        }
    inst = db.get(Institution, pin.institution_id)
    summary = _build_student_academic_summary(db, stu)
    pin.uses_count += 1
    remaining = max(0, pin.max_uses - pin.uses_count)
    return {
        "outcome": "AUTHENTIC_GRADUATE_PIN",
        "valid": True,
        "message": f"Graduated academic record verified via PIN ({remaining} check(s) remaining).",
        "pin_code": pin.pin_code,
        "uses_count": pin.uses_count,
        "max_uses": pin.max_uses,
        "remaining_uses": remaining,
        "holder_name": stu.full_name,
        "student_number": stu.student_number,
        "institution_name": inst.name if inst else None,
        "institution_country": inst.country if inst else None,
        "graduation_year": stu.graduation_year,
        "status": stu.status,
        "cumulative_gpa": summary.get("cumulative_gpa"),
        "total_credits": summary.get("total_credits"),
        "issued_at": pin.created_at.isoformat() if pin.created_at else None,
    }


@router.get("/student/verification-pins")
def list_student_verification_pins(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    graduated_profiles = (
        db.query(Student)
        .filter(Student.user_id == user.id, Student.status == "graduated")
        .all()
    )
    pins = (
        db.query(StudentVerificationPin)
        .filter(StudentVerificationPin.user_id == user.id)
        .order_by(StudentVerificationPin.created_at.desc())
        .all()
    )
    return {
        "eligible_graduated_profiles": [
            {
                "id": s.id,
                "student_number": s.student_number,
                "full_name": s.full_name,
                "institution_id": s.institution_id,
                "graduation_year": s.graduation_year,
            }
            for s in graduated_profiles
        ],
        "pins": [
            {
                "id": p.id,
                "student_id": p.student_id,
                "institution_id": p.institution_id,
                "pin_code": p.pin_code,
                "purpose": p.purpose,
                "max_uses": p.max_uses,
                "uses_count": p.uses_count,
                "remaining_uses": max(0, p.max_uses - p.uses_count),
                "fee_amount": p.fee_amount,
                "currency": p.currency,
                "payment_status": p.payment_status,
                "is_active": p.is_active,
                "expires_at": p.expires_at.isoformat() if p.expires_at else None,
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in pins
        ],
    }


@router.post("/student/verification-pins/purchase", status_code=status.HTTP_201_CREATED)
def purchase_student_verification_pin(
    payload: VerificationPinPurchasePayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Graduated students only: purchase a quick-check verification PIN (like WAEC/JAMB/NECO e-PIN)."""
    stu = db.get(Student, payload.student_id)
    if not stu or stu.user_id != user.id:
        raise HTTPException(status_code=404, detail="Student record not found for your account.")
    if stu.status != "graduated":
        raise HTTPException(
            status_code=403,
            detail="Verification PINs are only available for graduated students.",
        )

    inst = db.get(Institution, stu.institution_id)
    country = user.country or (inst.country if inst else None)
    base_usd = 5.0
    if country:
        target_curr = currency_for_country(country)
        fee_amount, _ = localize_usd_amount(base_usd, target_curr)
        currency = target_curr
    else:
        fee_amount = base_usd
        currency = "USD"

    pin_code = f"EDV-PIN-{secrets.token_hex(4).upper()}"
    pin = StudentVerificationPin(
        user_id=user.id,
        student_id=stu.id,
        institution_id=stu.institution_id,
        credential_id=payload.credential_id,
        pin_code=pin_code,
        purpose=payload.purpose.strip() or "Employer / School Quick Verification",
        max_uses=payload.max_uses,
        uses_count=0,
        fee_amount=fee_amount,
        currency=currency,
        payment_status="pending",
        is_active=False,
    )
    db.add(pin)
    db.flush()

    checkout = create_checkout(
        db,
        user=user,
        amount=fee_amount,
        currency=currency,
        purpose=f"Graduated Verification PIN ({payload.max_uses} uses)",
        metadata={
            "verification_pin_id": pin.id,
            "student_id": stu.id,
            "pin_code": pin.pin_code,
        },
        country=country,
        provider=payload.provider,
        institution_id=stu.institution_id,
    )
    return {
        "pin": {
            "id": pin.id,
            "pin_code": pin.pin_code,
            "max_uses": pin.max_uses,
            "fee_amount": pin.fee_amount,
            "currency": pin.currency,
            "payment_status": pin.payment_status,
        },
        **checkout,
    }


@router.get("/public/verify-pin/{pin_code}")
def public_verify_pin(pin_code: str, request: Request, db: Session = Depends(get_db)):
    pin = db.query(StudentVerificationPin).filter(StudentVerificationPin.pin_code == pin_code.strip().upper()).first()
    result = _evaluate_verification_pin(db, pin)
    record_audit_log(
        db,
        action="public.verify_pin",
        resource_type="verification_pin",
        resource_id=pin.id if pin else pin_code,
        institution_id=pin.institution_id if pin else None,
        ip_address=get_client_ip(request),
        details={"outcome": result["outcome"]},
    )
    db.commit()
    return result


@router.get("/public/verify/{verification_code}")
def public_verify_code(verification_code: str, request: Request, db: Session = Depends(get_db)):
    normalized = verification_code.strip().upper()
    if normalized.startswith("EDV-PIN-"):
        return public_verify_pin(normalized, request, db)
    cred = db.query(Credential).filter(Credential.verification_code == normalized).first()
    result = _evaluate_credential_authenticity(db, cred)
    record_audit_log(
        db,
        action="public.verify_code",
        resource_type="credential",
        resource_id=cred.id if cred else verification_code,
        institution_id=cred.institution_id if cred else None,
        ip_address=get_client_ip(request),
        details={"outcome": result["outcome"]},
    )
    db.commit()
    return result


@router.post("/public/verify/upload")
async def public_verify_uploaded_pdf(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read()
    digest = sha256_bytes(content)
    cred = db.query(Credential).filter(Credential.pdf_sha256 == digest).first()
    if not cred:
        return {
            "outcome": "DOCUMENT_ALTERED",
            "valid": False,
            "uploaded_sha256": digest,
            "message": "Uploaded file hash does not match any authentic issued EDUVAULT document.",
        }
    res = _evaluate_credential_authenticity(db, cred)
    res["uploaded_sha256"] = digest
    return res


@router.post("/verifications/organizations", status_code=status.HTTP_201_CREATED)
def register_organization(
    payload: OrganizationCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    org = Organization(
        owner_user_id=user.id,
        name=payload.name.strip(),
        org_type=payload.org_type,
        country=payload.country.strip(),
        website=payload.website,
        official_email=payload.official_email.lower().strip(),
        registration_number=payload.registration_number,
        is_verified=False,
    )
    db.add(org)
    db.flush()
    record_audit_log(
        db,
        action="organization.registered",
        resource_type="organization",
        resource_id=org.id,
        actor_user_id=user.id,
        details={"name": org.name, "org_type": org.org_type},
    )
    db.commit()
    return {"id": org.id, "name": org.name, "org_type": org.org_type, "country": org.country, "is_verified": org.is_verified}


@router.post("/verifications/organizations/{org_id}/verify")
def verify_organization(
    org_id: str,
    admin: User = Depends(require_platform_roles({"super_admin", "support_officer", "security_admin"})),
    db: Session = Depends(get_db),
):
    org = db.get(Organization, org_id)
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found.")
    org.is_verified = True
    notify_user(
        db,
        user_id=org.owner_user_id,
        title="Organization Verified",
        message=f"{org.name} has been verified and may now submit candidate-consented verification requests.",
        category="verification",
    )
    record_audit_log(
        db,
        action="organization.verified",
        resource_type="organization",
        resource_id=org.id,
        actor_user_id=admin.id,
    )
    db.commit()
    return {"id": org.id, "name": org.name, "is_verified": org.is_verified}


@router.get("/verifications/organizations")
def list_organizations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Organization)
    if user.role not in {"super_admin", "support_officer", "security_admin"}:
        q = q.filter(Organization.owner_user_id == user.id)
    return [
        {
            "id": o.id,
            "name": o.name,
            "org_type": o.org_type,
            "country": o.country,
            "official_email": o.official_email,
            "registration_number": o.registration_number,
            "is_verified": o.is_verified,
        }
        for o in q.all()
    ]


@router.post("/verifications/requests", status_code=status.HTTP_201_CREATED)
def create_verification_request(
    payload: VerificationRequestCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    org = db.query(Organization).filter(Organization.id == payload.organization_id, Organization.owner_user_id == user.id).first()
    if not org and user.role != "super_admin":
        raise HTTPException(status_code=403, detail="Organization not found or unauthorized.")
    if org and not org.is_verified and user.role != "super_admin":
        raise HTTPException(
            status_code=403,
            detail="Your organization must be verified by EDUVAULT before requesting candidate academic records.",
        )

    cred = db.query(Credential).filter(Credential.verification_code == payload.verification_code.strip().upper()).first()
    if not cred:
        raise HTTPException(status_code=404, detail="Credential verification code not found.")

    vr = VerificationRequest(
        organization_id=payload.organization_id,
        requested_by_user_id=user.id,
        student_id=cred.student_id,
        institution_id=cred.institution_id,
        credential_id=cred.id,
        purpose=payload.purpose,
        consent_status="pending_student",
        verification_status="pending",
    )
    db.add(vr)
    stu = db.get(Student, cred.student_id)
    if stu and stu.user_id:
        notify_user(
            db,
            user_id=stu.user_id,
            title="Academic Verification Consent Requested",
            message=f"{org.name if org else 'An organization'} requested verification of your academic credential ({cred.document_ref}).",
            category="verification",
        )
    db.commit()
    return {
        "id": vr.id,
        "consent_status": vr.consent_status,
        "verification_status": vr.verification_status,
        "credential_id": vr.credential_id,
    }


@router.get("/verifications/requests")
def list_verification_requests(
    institution_id: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(VerificationRequest)
    if institution_id:
        assert_institution_access(db, user, institution_id, allowed_roles={"institution_admin", "registrar", "exam_officer"})
        q = q.filter(VerificationRequest.institution_id == institution_id)
    elif user.role in {"employer", "verifying_org"}:
        org_ids = [o.id for o in db.query(Organization.id).filter(Organization.owner_user_id == user.id).all()]
        q = q.filter(VerificationRequest.organization_id.in_(org_ids)) if org_ids else q.filter(False)
    elif user.role != "super_admin":
        student_ids = [s.id for s in db.query(Student.id).filter(Student.user_id == user.id).all()]
        q = q.filter(VerificationRequest.student_id.in_(student_ids)) if student_ids else q.filter(False)

    items = q.order_by(VerificationRequest.created_at.desc()).all()
    out = []
    for vr in items:
        org = db.get(Organization, vr.organization_id)
        inst = db.get(Institution, vr.institution_id)
        cred = db.get(Credential, vr.credential_id) if vr.credential_id else None
        out.append(
            {
                "id": vr.id,
                "organization_name": org.name if org else None,
                "institution_name": inst.name if inst else None,
                "purpose": vr.purpose,
                "consent_status": vr.consent_status,
                "verification_status": vr.verification_status,
                "document_ref": cred.document_ref if cred else None,
                "report": vr.report_json if vr.consent_status == "approved" else {},
                "created_at": vr.created_at.isoformat() if vr.created_at else None,
            }
        )
    return out


@router.post("/verifications/requests/{request_id}/consent")
def student_consent_verification(
    request_id: str,
    payload: ConsentDecisionPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    vr = db.get(VerificationRequest, request_id)
    if not vr:
        raise HTTPException(status_code=404, detail="Verification request not found.")
    stu = db.get(Student, vr.student_id)
    if not stu or stu.user_id != user.id:
        raise HTTPException(status_code=403, detail="Only the candidate may grant or deny consent.")

    vr.consent_status = payload.decision
    if payload.decision == "denied":
        vr.verification_status = "rejected"
    else:
        cred = db.get(Credential, vr.credential_id) if vr.credential_id else None
        if cred:
            vr.report_json = _evaluate_credential_authenticity(db, cred)
    record_audit_log(
        db,
        action=f"verification.consent_{payload.decision}",
        resource_type="verification_request",
        resource_id=vr.id,
        actor_user_id=user.id,
        institution_id=vr.institution_id,
    )
    db.commit()
    return {"id": vr.id, "consent_status": vr.consent_status, "verification_status": vr.verification_status}


@router.post("/verifications/requests/{request_id}/complete")
def complete_verification_request(
    request_id: str,
    payload: VerificationCompletePayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    vr = db.get(VerificationRequest, request_id)
    if not vr:
        raise HTTPException(status_code=404, detail="Verification request not found.")
    assert_institution_access(db, user, vr.institution_id, allowed_roles={"institution_admin", "registrar"})
    if vr.consent_status != "approved":
        raise HTTPException(status_code=400, detail="Candidate consent is required before completing verification.")

    vr.verification_status = payload.verification_status
    vr.verified_by = user.id
    vr.verified_at = datetime.now(timezone.utc)
    report = dict(vr.report_json or {})
    report["institution_officer_notes"] = payload.notes
    report["verified_at"] = vr.verified_at.isoformat()
    vr.report_json = report

    notify_user(
        db,
        user_id=vr.requested_by_user_id,
        title="Verification Request Completed",
        message=f"Academic verification status: {vr.verification_status.upper()}.",
        category="verification",
    )
    db.commit()
    return {"id": vr.id, "verification_status": vr.verification_status, "report": vr.report_json}
