"""Phase 9 Ecosystem Router:
- Scoped API Keys & Usage Analytics (ERP / SIS integration)
- Secure Global Search (strictly tenant- and role-isolated)
- Report Exports (CSV, Excel XLSX, and PDF)
"""
import csv
import io
import secrets
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import Response
from openpyxl import Workbook
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.core.audit import record_audit_log
from app.core.config import settings
from app.core.database import get_db
from app.core.deps import assert_institution_access, get_current_user, require_platform_roles
from app.core.security import hash_token
from app.models.academic import AcademicResult, Student
from app.models.billing import Payment
from app.models.credential import Credential
from app.models.institution import Department, Institution, Programme
from app.models.user import InstitutionMembership, PlatformSetting, User
from app.services.pdf_transcript import generate_simple_document_pdf

router = APIRouter(tags=["API Ecosystem, Global Search & Report Exports"])


class ApiKeyCreate(BaseModel):
    institution_id: str
    label: str = Field(min_length=2, max_length=120)
    scopes: list[str] = Field(default_factory=lambda: ["students:read", "results:write", "credentials:verify"])


def _load_api_keys(db: Session) -> list[dict]:
    setting = db.get(PlatformSetting, "api_clients_registry")
    return list((setting.value_json or {}).get("keys", [])) if setting else []


def _save_api_keys(db: Session, keys: list[dict], actor_id: str) -> None:
    setting = db.get(PlatformSetting, "api_clients_registry")
    if setting:
        setting.value_json = {"keys": keys}
        setting.updated_by = actor_id
    else:
        db.add(PlatformSetting(key="api_clients_registry", value_json={"keys": keys}, updated_by=actor_id))


@router.post("/integrations/api-keys", status_code=status.HTTP_201_CREATED)
def create_api_key(
    payload: ApiKeyCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, payload.institution_id, allowed_roles={"institution_admin"})
    raw_key = f"edv_live_{secrets.token_urlsafe(28)}"
    key_id = f"ak_{secrets.token_hex(6)}"
    keys = _load_api_keys(db)
    entry = {
        "id": key_id,
        "institution_id": payload.institution_id,
        "label": payload.label.strip(),
        "key_prefix": raw_key[:14],
        "key_hash": hash_token(raw_key),
        "scopes": payload.scopes,
        "usage_count": 0,
        "is_active": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    keys.append(entry)
    _save_api_keys(db, keys, user.id)
    record_audit_log(
        db,
        action="integration.api_key_created",
        resource_type="api_key",
        resource_id=key_id,
        actor_user_id=user.id,
        institution_id=payload.institution_id,
        details={"label": payload.label, "scopes": payload.scopes},
    )
    db.commit()
    return {
        "id": key_id,
        "label": entry["label"],
        "api_key": raw_key,  # Returned once on creation
        "key_prefix": entry["key_prefix"],
        "scopes": entry["scopes"],
    }


@router.get("/integrations/api-keys")
def list_api_keys(
    institution_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles={"institution_admin"})
    return [
        {k: v for k, v in item.items() if k != "key_hash"}
        for item in _load_api_keys(db)
        if item.get("institution_id") == institution_id
    ]


@router.delete("/integrations/api-keys/{key_id}")
def revoke_api_key(
    key_id: str,
    institution_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles={"institution_admin"})
    keys = _load_api_keys(db)
    found = False
    for item in keys:
        if item["id"] == key_id and item["institution_id"] == institution_id:
            item["is_active"] = False
            found = True
    if not found:
        raise HTTPException(status_code=404, detail="API key not found.")
    _save_api_keys(db, keys, user.id)
    db.commit()
    return {"id": key_id, "is_active": False}


@router.get("/integrations/sis/students")
def sis_sync_students(
    x_api_key: str = Header(..., alias="X-API-Key"),
    db: Session = Depends(get_db),
):
    """External University SIS/ERP endpoint authenticated via scoped X-API-Key."""
    hashed = hash_token(x_api_key)
    keys = _load_api_keys(db)
    matched = next((k for k in keys if k.get("key_hash") == hashed and k.get("is_active")), None)
    if not matched:
        raise HTTPException(status_code=401, detail="Invalid or revoked API key.")
    if "students:read" not in matched.get("scopes", []):
        raise HTTPException(status_code=403, detail="API key lacks 'students:read' scope.")

    matched["usage_count"] = int(matched.get("usage_count", 0)) + 1
    _save_api_keys(db, keys, "api_key_gateway")
    db.commit()

    inst_id = matched["institution_id"]
    students = db.query(Student).filter(Student.institution_id == inst_id).limit(500).all()
    return {
        "institution_id": inst_id,
        "count": len(students),
        "students": [
            {"id": s.id, "student_number": s.student_number, "full_name": s.full_name, "status": s.status}
            for s in students
        ],
    }


@router.get("/search")
def secure_global_search(
    q: str,
    institution_id: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Authorized, tenant-isolated search across students, departments, programmes, and credentials."""
    term = q.strip()
    if len(term) < 2:
        return {"students": [], "credentials": [], "departments": [], "programmes": []}
    pattern = f"%{term}%"

    if user.role == "super_admin":
        allowed_inst_ids = None  # unrestricted for platform super admin
    else:
        memberships = (
            db.query(InstitutionMembership)
            .filter(
                InstitutionMembership.user_id == user.id,
                InstitutionMembership.is_active.is_(True),
                InstitutionMembership.role.in_(["institution_admin", "registrar", "exam_officer", "lecturer"]),
            )
            .all()
        )
        allowed_inst_ids = [m.institution_id for m in memberships]
        if institution_id:
            if institution_id not in allowed_inst_ids:
                raise HTTPException(status_code=403, detail="Unauthorized institution search scope.")
            allowed_inst_ids = [institution_id]

    if allowed_inst_ids == []:
        # Students only search their own records
        own_students = db.query(Student).filter(Student.user_id == user.id).all()
        own_ids = [s.id for s in own_students]
        creds = (
            db.query(Credential)
            .filter(
                Credential.student_id.in_(own_ids),
                (Credential.document_ref.ilike(pattern)) | (Credential.verification_code.ilike(pattern)),
            )
            .all()
            if own_ids
            else []
        )
        return {
            "students": [
                {"id": s.id, "student_number": s.student_number, "full_name": s.full_name}
                for s in own_students
                if term.lower() in s.full_name.lower() or term.lower() in s.student_number.lower()
            ],
            "credentials": [{"id": c.id, "document_ref": c.document_ref, "verification_code": c.verification_code} for c in creds],
            "departments": [],
            "programmes": [],
        }

    stu_q = db.query(Student).filter(
        (Student.full_name.ilike(pattern)) | (Student.student_number.ilike(pattern)) | (Student.email.ilike(pattern))
    )
    cred_q = db.query(Credential).filter(
        (Credential.document_ref.ilike(pattern)) | (Credential.verification_code.ilike(pattern))
    )
    dept_q = db.query(Department).filter((Department.name.ilike(pattern)) | (Department.code.ilike(pattern)))
    prog_q = db.query(Programme).filter((Programme.name.ilike(pattern)) | (Programme.code.ilike(pattern)))

    if allowed_inst_ids is not None:
        stu_q = stu_q.filter(Student.institution_id.in_(allowed_inst_ids))
        cred_q = cred_q.filter(Credential.institution_id.in_(allowed_inst_ids))
        dept_q = dept_q.filter(Department.institution_id.in_(allowed_inst_ids))
        prog_q = prog_q.filter(Programme.institution_id.in_(allowed_inst_ids))

    return {
        "students": [
            {"id": s.id, "institution_id": s.institution_id, "student_number": s.student_number, "full_name": s.full_name}
            for s in stu_q.limit(25).all()
        ],
        "credentials": [
            {"id": c.id, "document_ref": c.document_ref, "verification_code": c.verification_code, "status": c.status}
            for c in cred_q.limit(25).all()
        ],
        "departments": [{"id": d.id, "code": d.code, "name": d.name} for d in dept_q.limit(15).all()],
        "programmes": [{"id": p.id, "code": p.code, "name": p.name} for p in prog_q.limit(15).all()],
    }


@router.get("/reports/institution/{institution_id}/export")
def export_institution_report(
    institution_id: str,
    format: str = "csv",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles={"institution_admin", "registrar", "exam_officer"})
    inst = db.get(Institution, institution_id)
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found.")

    rows = (
        db.query(AcademicResult, Student)
        .join(Student, Student.id == AcademicResult.student_id)
        .filter(AcademicResult.institution_id == institution_id)
        .order_by(Student.student_number)
        .all()
    )
    headers = ["Student Number", "Full Name", "Total Score", "Grade", "Grade Point", "Credits", "Status"]
    data_rows = [
        [s.student_number, s.full_name, r.total_score, r.grade, r.grade_point, r.credit_units, r.status]
        for r, s in rows
    ]

    fmt = format.lower()
    if fmt == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = "Academic Results"
        ws.append(headers)
        for dr in data_rows:
            ws.append(dr)
        buf = io.BytesIO()
        wb.save(buf)
        return Response(
            content=buf.getvalue(),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{inst.slug}_results.xlsx"'},
        )
    if fmt == "pdf":
        from app.services.storage import storage

        pdf_bytes = generate_simple_document_pdf(
            title=f"{inst.name} — Institutional Academic Summary",
            subtitle=f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            rows=[
                ("Institution", inst.name),
                ("Country", inst.country),
                ("Total Result Rows Exported", str(len(data_rows))),
                ("Published Results", str(sum(1 for r, _ in rows if r.status == "published"))),
            ],
        )
        storage.save_bytes(f"reports/{inst.slug}_summary.pdf", pdf_bytes, content_type="application/pdf")
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{inst.slug}_summary.pdf"'},
        )

    sio = io.StringIO()
    writer = csv.writer(sio)
    writer.writerow(headers)
    writer.writerows(data_rows)
    return Response(
        content=sio.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{inst.slug}_results.csv"'},
    )


@router.get("/reports/platform/export")
def export_platform_revenue_report(
    format: str = "csv",
    admin: User = Depends(require_platform_roles({"super_admin", "finance_officer"})),
    db: Session = Depends(get_db),
):
    payments = db.query(Payment).order_by(Payment.created_at.desc()).all()
    headers = ["Invoice", "Provider", "Reference", "Amount", "Currency", "Status", "Purpose"]
    data_rows = [
        [p.invoice_number, p.provider, p.provider_reference, p.amount, p.currency, p.status, p.purpose]
        for p in payments
    ]
    if format.lower() == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = "Platform Revenue"
        ws.append(headers)
        for dr in data_rows:
            ws.append(dr)
        buf = io.BytesIO()
        wb.save(buf)
        return Response(
            content=buf.getvalue(),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="eduvault_platform_revenue.xlsx"'},
        )
    sio = io.StringIO()
    writer = csv.writer(sio)
    writer.writerow(headers)
    writer.writerows(data_rows)
    return Response(
        content=sio.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="eduvault_platform_revenue.csv"'},
    )
