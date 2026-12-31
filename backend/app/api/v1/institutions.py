import re
import secrets
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from app.core.audit import notify_user, record_audit_log
from app.core.config import settings
from app.core.crypto import generate_ed25519_keypair
from app.core.database import get_db
from app.core.deps import assert_institution_access, get_client_ip, get_current_user, require_platform_roles
from app.core.security import hash_password
from app.models.institution import GradingScheme, Institution, InstitutionSigningKey
from app.models.user import InstitutionMembership, User
from app.services.currency import currency_for_country
from app.services.grading import DEFAULT_GLOBAL_4_SCALE
from app.services.storage import storage

router = APIRouter(prefix="/institutions", tags=["Institutions"])

VALID_CATEGORIES = {
    "Secondary School",
    "College",
    "Polytechnic",
    "University",
    "Technical and Vocational Institution",
    "Professional Training Institution",
    "Other",
}

STRUCTURE_PROFILES: dict[str, dict] = {
    "University": {
        "division_singular": "Faculty / School",
        "division_plural": "Faculties & Schools",
        "subdivision_singular": "Department",
        "subdivision_plural": "Departments",
        "programme_singular": "Degree Programme",
        "programme_plural": "Degree Programmes",
        "level_singular": "Level",
        "level_plural": "Levels",
        "level_options": ["100", "200", "300", "400", "500", "600", "Postgraduate"],
        "course_singular": "Course",
        "course_plural": "Courses",
        "student_id_label": "Matriculation / Student ID",
        "period_type": "semester",
        "default_periods": ["First Semester", "Second Semester"],
        "use_faculties": True,
        "use_departments": True,
        "use_programmes": True,
        "use_credit_units": True,
        "use_class_positions": False,
    },
    "Polytechnic": {
        "division_singular": "School",
        "division_plural": "Schools",
        "subdivision_singular": "Department",
        "subdivision_plural": "Departments",
        "programme_singular": "Diploma Programme",
        "programme_plural": "Diploma Programmes",
        "level_singular": "Level",
        "level_plural": "Levels",
        "level_options": ["ND I", "ND II", "HND I", "HND II"],
        "course_singular": "Course",
        "course_plural": "Courses",
        "student_id_label": "Matriculation Number",
        "period_type": "semester",
        "default_periods": ["First Semester", "Second Semester"],
        "use_faculties": True,
        "use_departments": True,
        "use_programmes": True,
        "use_credit_units": True,
        "use_class_positions": False,
    },
    "College": {
        "division_singular": "School / Division",
        "division_plural": "Schools & Divisions",
        "subdivision_singular": "Department",
        "subdivision_plural": "Departments",
        "programme_singular": "Programme / Major",
        "programme_plural": "Programmes & Majors",
        "level_singular": "Year / Level",
        "level_plural": "Years / Levels",
        "level_options": ["Year 1", "Year 2", "Year 3", "Year 4"],
        "course_singular": "Course",
        "course_plural": "Courses",
        "student_id_label": "Student ID",
        "period_type": "semester",
        "default_periods": ["First Semester", "Second Semester"],
        "use_faculties": True,
        "use_departments": True,
        "use_programmes": True,
        "use_credit_units": True,
        "use_class_positions": False,
    },
    "Secondary School": {
        "division_singular": "School Section",
        "division_plural": "School Sections",
        "subdivision_singular": "Stream / Arm",
        "subdivision_plural": "Streams & Arms",
        "programme_singular": "Curriculum Track",
        "programme_plural": "Curriculum Tracks",
        "level_singular": "Class",
        "level_plural": "Classes",
        "level_options": ["JSS 1", "JSS 2", "JSS 3", "SS 1", "SS 2", "SS 3"],
        "course_singular": "Subject",
        "course_plural": "Subjects",
        "student_id_label": "Admission Number",
        "period_type": "term",
        "default_periods": ["First Term", "Second Term", "Third Term"],
        "use_faculties": True,
        "use_departments": True,
        "use_programmes": False,
        "use_credit_units": False,
        "use_class_positions": True,
    },
    "Technical and Vocational Institution": {
        "division_singular": "Trade School / Sector",
        "division_plural": "Trade Schools & Sectors",
        "subdivision_singular": "Trade Department",
        "subdivision_plural": "Trade Departments",
        "programme_singular": "Vocational Track",
        "programme_plural": "Vocational Tracks",
        "level_singular": "Stage",
        "level_plural": "Stages",
        "level_options": ["Level 1", "Level 2", "Level 3", "Advanced"],
        "course_singular": "Competency Module",
        "course_plural": "Competency Modules",
        "student_id_label": "Trainee ID",
        "period_type": "term",
        "default_periods": ["Term 1", "Term 2", "Term 3"],
        "use_faculties": True,
        "use_departments": True,
        "use_programmes": True,
        "use_credit_units": True,
        "use_class_positions": False,
    },
    "Professional Training Institution": {
        "division_singular": "Academy / Directorate",
        "division_plural": "Academies & Directorates",
        "subdivision_singular": "Practice Area",
        "subdivision_plural": "Practice Areas",
        "programme_singular": "Certification Programme",
        "programme_plural": "Certification Programmes",
        "level_singular": "Diet / Stage",
        "level_plural": "Diets & Stages",
        "level_options": ["Foundation", "Skills / Intermediate", "Professional", "Fellowship"],
        "course_singular": "Paper / Module",
        "course_plural": "Papers & Modules",
        "student_id_label": "Candidate Number",
        "period_type": "term",
        "default_periods": ["Diet 1", "Diet 2"],
        "use_faculties": True,
        "use_departments": True,
        "use_programmes": True,
        "use_credit_units": False,
        "use_class_positions": False,
    },
    "Other": {
        "division_singular": "Division / School",
        "division_plural": "Divisions & Schools",
        "subdivision_singular": "Department / Unit",
        "subdivision_plural": "Departments & Units",
        "programme_singular": "Programme",
        "programme_plural": "Programmes",
        "level_singular": "Level / Group",
        "level_plural": "Levels & Groups",
        "level_options": ["Level 1", "Level 2", "Level 3", "Level 4"],
        "course_singular": "Course / Subject",
        "course_plural": "Courses & Subjects",
        "student_id_label": "Student ID",
        "period_type": "semester",
        "default_periods": ["First Period", "Second Period"],
        "use_faculties": True,
        "use_departments": True,
        "use_programmes": True,
        "use_credit_units": True,
        "use_class_positions": False,
    },
}


def resolve_institution_structure(inst: Institution) -> dict:
    base = dict(STRUCTURE_PROFILES.get(inst.category, STRUCTURE_PROFILES["Other"]))
    overrides = ((inst.settings_json or {}).get("structure_config")) or {}
    if isinstance(overrides, dict):
        for k, v in overrides.items():
            if v is not None:
                base[k] = v
    return base


def resolve_delegation_policy(inst: Institution) -> dict:
    is_secondary = inst.category == "Secondary School"
    defaults: dict = {
        "course_allocation_roles": (
            ["institution_admin", "exam_officer", "registrar"]
            if is_secondary
            else ["institution_admin", "hod", "exam_officer"]
        ),
        "registrar_can_create_staff": True,
        "hod_can_create_lecturers": True,
        "exam_officer_can_create_lecturers": is_secondary,
        "hod_can_review_results": True,
    }
    overrides = ((inst.settings_json or {}).get("delegation_policy")) or {}
    if isinstance(overrides, dict):
        for k, v in overrides.items():
            if v is not None and k in defaults:
                defaults[k] = v
    return defaults


class InstitutionCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    category: str
    country: str
    state_region: str
    city: str
    address: str
    website: str | None = None
    official_email: EmailStr
    phone: str
    accreditation_number: str | None = None
    logo_url: str | None = None
    primary_color: str = "#0F172A"
    accent_color: str = "#2563EB"
    rep_name: str
    rep_designation: str
    accreditation_doc_url: str | None = None
    currency: str | None = None


class InstitutionUpdate(BaseModel):
    name: str | None = None
    website: str | None = None
    phone: str | None = None
    address: str | None = None
    logo_url: str | None = None
    primary_color: str | None = None
    accent_color: str | None = None
    currency: str | None = None
    settings_json: dict | None = None


class RejectPayload(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class StaffCreatePayload(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=255)
    role: str = Field(pattern="^(institution_admin|hod|lecturer|exam_officer|registrar)$")
    department_id: str | None = None
    password: str | None = Field(default=None, min_length=8)


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:80]
    return f"{base}-{secrets.token_hex(3)}"


def _serialize_institution(inst: Institution) -> dict:
    return {
        "id": inst.id,
        "name": inst.name,
        "slug": inst.slug,
        "category": inst.category,
        "country": inst.country,
        "state_region": inst.state_region,
        "city": inst.city,
        "address": inst.address,
        "website": inst.website,
        "official_email": inst.official_email,
        "phone": inst.phone,
        "accreditation_number": inst.accreditation_number,
        "logo_url": inst.logo_url,
        "primary_color": inst.primary_color,
        "accent_color": inst.accent_color,
        "rep_name": inst.rep_name,
        "rep_designation": inst.rep_designation,
        "status": inst.status,
        "rejection_reason": inst.rejection_reason,
        "currency": inst.currency,
        "settings_json": inst.settings_json or {},
        "structure_config": resolve_institution_structure(inst),
        "delegation_policy": resolve_delegation_policy(inst),
        "approved_at": inst.approved_at.isoformat() if inst.approved_at else None,
        "created_at": inst.created_at.isoformat() if inst.created_at else None,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def register_institution(
    payload: InstitutionCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.category not in VALID_CATEGORIES:
        raise HTTPException(status_code=400, detail=f"Invalid institution category. Allowed: {sorted(VALID_CATEGORIES)}")

    inst = Institution(
        name=payload.name.strip(),
        slug=_slugify(payload.name),
        category=payload.category,
        country=payload.country.strip(),
        state_region=payload.state_region.strip(),
        city=payload.city.strip(),
        address=payload.address.strip(),
        website=payload.website,
        official_email=payload.official_email.lower().strip(),
        phone=payload.phone.strip(),
        accreditation_number=payload.accreditation_number,
        logo_url=payload.logo_url,
        primary_color=payload.primary_color,
        accent_color=payload.accent_color,
        rep_name=payload.rep_name.strip(),
        rep_designation=payload.rep_designation.strip(),
        accreditation_doc_url=payload.accreditation_doc_url,
        currency=(payload.currency or currency_for_country(payload.country)).upper(),
        status="pending",
    )
    db.add(inst)
    db.flush()

    db.add(
        InstitutionMembership(
            user_id=current_user.id,
            institution_id=inst.id,
            role="institution_admin",
            permissions_json=["*"],
        )
    )
    # Seed a default configurable 4.0 grading scheme (institution can customize or add others)
    db.add(
        GradingScheme(
            institution_id=inst.id,
            name="Standard 4.0 GPA Scale",
            scale_type="gpa_4",
            max_point=4.0,
            pass_mark=50.0,
            rules_json=DEFAULT_GLOBAL_4_SCALE,
            is_default=True,
        )
    )
    record_audit_log(
        db,
        action="institution.register",
        resource_type="institution",
        resource_id=inst.id,
        actor_user_id=current_user.id,
        institution_id=inst.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return _serialize_institution(inst)


@router.get("")
def list_institutions(
    status_filter: str | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Institution)
    if current_user.role not in {"super_admin", "support_officer", "finance_officer", "security_admin"}:
        inst_ids = [
            m.institution_id
            for m in db.query(InstitutionMembership)
            .filter(InstitutionMembership.user_id == current_user.id, InstitutionMembership.is_active.is_(True))
            .all()
        ]
        q = q.filter(Institution.id.in_(inst_ids)) if inst_ids else q.filter(False)
    if status_filter:
        q = q.filter(Institution.status == status_filter)
    return [_serialize_institution(i) for i in q.order_by(Institution.created_at.desc()).all()]


@router.get("/structure-presets")
def get_structure_presets():
    """Return default administrative hierarchy templates for every supported institution category."""
    return STRUCTURE_PROFILES


@router.get("/{institution_id}")
def get_institution(
    institution_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, current_user, institution_id)
    inst = db.get(Institution, institution_id)
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found.")
    return _serialize_institution(inst)


@router.patch("/{institution_id}")
def update_institution(
    institution_id: str,
    payload: InstitutionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, current_user, institution_id, allowed_roles={"institution_admin"})
    inst = db.get(Institution, institution_id)
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        if field == "settings_json" and isinstance(value, dict):
            inst.settings_json = {**(inst.settings_json or {}), **value}
        else:
            setattr(inst, field, value)
    db.commit()
    return _serialize_institution(inst)


@router.post("/{institution_id}/approve")
def approve_institution(
    institution_id: str,
    request: Request,
    admin: User = Depends(require_platform_roles({"super_admin"})),
    db: Session = Depends(get_db),
):
    inst = db.get(Institution, institution_id)
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found.")
    inst.status = "approved"
    inst.rejection_reason = None
    inst.approved_by = admin.id
    inst.approved_at = datetime.now(timezone.utc)

    # Ensure active Ed25519 signing key exists for cryptographic credential signing
    existing_key = (
        db.query(InstitutionSigningKey)
        .filter(InstitutionSigningKey.institution_id == inst.id, InstitutionSigningKey.is_active.is_(True))
        .first()
    )
    if not existing_key:
        key_id, pub_pem, enc_priv = generate_ed25519_keypair()
        db.add(
            InstitutionSigningKey(
                institution_id=inst.id,
                key_id=key_id,
                algorithm="Ed25519",
                public_key_pem=pub_pem,
                encrypted_private_key=enc_priv,
                is_active=True,
            )
        )

    # Notify institution admins
    admins = (
        db.query(InstitutionMembership)
        .filter(InstitutionMembership.institution_id == inst.id, InstitutionMembership.role == "institution_admin")
        .all()
    )
    for m in admins:
        notify_user(
            db,
            user_id=m.user_id,
            title="Institution Approved",
            message=f"{inst.name} has been verified and approved on EDUVAULT. Digital signing keys are active.",
            category="institution",
        )

    record_audit_log(
        db,
        action="institution.approve",
        resource_type="institution",
        resource_id=inst.id,
        actor_user_id=admin.id,
        institution_id=inst.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return _serialize_institution(inst)


@router.post("/{institution_id}/reject")
def reject_institution(
    institution_id: str,
    payload: RejectPayload,
    admin: User = Depends(require_platform_roles({"super_admin"})),
    db: Session = Depends(get_db),
):
    inst = db.get(Institution, institution_id)
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found.")
    inst.status = "rejected"
    inst.rejection_reason = payload.reason
    record_audit_log(
        db,
        action="institution.reject",
        resource_type="institution",
        resource_id=inst.id,
        actor_user_id=admin.id,
        institution_id=inst.id,
        details={"reason": payload.reason},
    )
    db.commit()
    return _serialize_institution(inst)


@router.post("/{institution_id}/suspend")
def toggle_suspend_institution(
    institution_id: str,
    admin: User = Depends(require_platform_roles({"super_admin"})),
    db: Session = Depends(get_db),
):
    inst = db.get(Institution, institution_id)
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found.")
    inst.status = "approved" if inst.status == "suspended" else "suspended"
    record_audit_log(
        db,
        action=f"institution.{inst.status}",
        resource_type="institution",
        resource_id=inst.id,
        actor_user_id=admin.id,
        institution_id=inst.id,
    )
    db.commit()
    return _serialize_institution(inst)


@router.delete("/{institution_id}")
def delete_institution(
    institution_id: str,
    request: Request,
    admin: User = Depends(require_platform_roles({"super_admin"})),
    db: Session = Depends(get_db),
):
    inst = db.get(Institution, institution_id)
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found.")
    inst_name = inst.name
    record_audit_log(
        db,
        action="institution.delete",
        resource_type="institution",
        resource_id=inst.id,
        actor_user_id=admin.id,
        institution_id=inst.id,
        ip_address=get_client_ip(request),
        details={"name": inst.name, "slug": inst.slug},
    )
    db.delete(inst)
    db.commit()
    return {"deleted": institution_id, "name": inst_name}


@router.get("/{institution_id}/staff")
def list_staff(
    institution_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(
        db, current_user, institution_id, allowed_roles={"institution_admin", "hod", "exam_officer", "registrar"}
    )
    rows = (
        db.query(InstitutionMembership, User)
        .join(User, User.id == InstitutionMembership.user_id)
        .filter(
            InstitutionMembership.institution_id == institution_id,
            InstitutionMembership.role.in_(["institution_admin", "hod", "lecturer", "exam_officer", "registrar"]),
        )
        .all()
    )
    return [
        {
            "membership_id": m.id,
            "user_id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "role": m.role,
            "department_id": m.department_id,
            "is_active": m.is_active,
        }
        for m, u in rows
    ]


@router.post("/{institution_id}/staff", status_code=status.HTTP_201_CREATED)
def add_staff(
    institution_id: str,
    payload: StaffCreatePayload,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    membership = assert_institution_access(
        db, current_user, institution_id, allowed_roles={"institution_admin", "registrar", "hod", "exam_officer"}
    )
    inst = db.get(Institution, institution_id)
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found.")

    actor_role = membership.role if membership else current_user.role
    if current_user.role != "super_admin" and actor_role != "institution_admin":
        policy = resolve_delegation_policy(inst)
        if actor_role == "registrar":
            if not policy["registrar_can_create_staff"] or payload.role not in {"hod", "exam_officer", "lecturer"}:
                raise HTTPException(status_code=403, detail="Registrar is not permitted to create this staff role.")
        elif actor_role == "hod":
            if not policy["hod_can_create_lecturers"] or payload.role != "lecturer":
                raise HTTPException(status_code=403, detail="HOD is only permitted to create lecturer accounts.")
            if membership and membership.department_id:
                if payload.department_id and payload.department_id != membership.department_id:
                    raise HTTPException(status_code=403, detail="HOD can only create lecturers in their own department.")
                payload.department_id = membership.department_id
        elif actor_role == "exam_officer":
            if not policy["exam_officer_can_create_lecturers"] or payload.role != "lecturer":
                raise HTTPException(
                    status_code=403, detail="Exam Officer is not permitted to create this staff role."
                )
        else:
            raise HTTPException(status_code=403, detail="Insufficient permissions to add staff.")
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    temp_password = None
    if not user:
        temp_password = payload.password or f"EduVault!{secrets.token_hex(4)}"
        user = User(
            email=email,
            password_hash=hash_password(temp_password),
            full_name=payload.full_name.strip(),
            role=payload.role,
        )
        db.add(user)
        db.flush()

    existing = (
        db.query(InstitutionMembership)
        .filter(
            InstitutionMembership.user_id == user.id,
            InstitutionMembership.institution_id == institution_id,
        )
        .first()
    )
    if existing:
        existing.role = payload.role
        existing.department_id = payload.department_id
        existing.is_active = True
    else:
        db.add(
            InstitutionMembership(
                user_id=user.id,
                institution_id=institution_id,
                role=payload.role,
                department_id=payload.department_id,
            )
        )

    record_audit_log(
        db,
        action="institution.add_staff",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=current_user.id,
        institution_id=institution_id,
        details={"role": payload.role},
    )
    db.commit()
    return {
        "user_id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": payload.role,
        "temporary_password": temp_password,
    }


class StaffUpdatePayload(BaseModel):
    role: str | None = Field(default=None, pattern="^(institution_admin|hod|lecturer|exam_officer|registrar)$")
    department_id: str | None = None
    permissions_json: list[str] | None = None
    is_active: bool | None = None


@router.patch("/{institution_id}/staff/{membership_id}")
def update_staff_membership(
    institution_id: str,
    membership_id: str,
    payload: StaffUpdatePayload,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, current_user, institution_id, allowed_roles={"institution_admin"})
    mem = (
        db.query(InstitutionMembership)
        .filter(InstitutionMembership.id == membership_id, InstitutionMembership.institution_id == institution_id)
        .first()
    )
    if not mem:
        raise HTTPException(status_code=404, detail="Staff membership not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(mem, k, v)
    record_audit_log(
        db,
        action="institution.update_staff",
        resource_type="institution_membership",
        resource_id=mem.id,
        actor_user_id=current_user.id,
        institution_id=institution_id,
        details=payload.model_dump(exclude_unset=True),
    )
    db.commit()
    return {"membership_id": mem.id, "role": mem.role, "is_active": mem.is_active, "permissions": mem.permissions_json}


SUSPICIOUS_SIGNATURES = (
    b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR",
    b"MZ\x90\x00",
    b"<?php",
    b"<script",
)

ALLOWED_MAGIC = {
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".webp": (b"RIFF",),
    ".pdf": (b"%PDF-",),
}


@router.post("/{institution_id}/upload-asset")
async def upload_institution_asset(
    institution_id: str,
    kind: str = "logo",
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload institutional logo or accreditation document with magic-byte & malware/script signature scanning."""
    assert_institution_access(db, current_user, institution_id, allowed_roles={"institution_admin"})
    if kind not in {"logo", "accreditation_doc"}:
        raise HTTPException(status_code=400, detail="kind must be 'logo' or 'accreditation_doc'.")
    inst = db.get(Institution, institution_id)
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found.")

    raw = await file.read()
    if len(raw) == 0 or len(raw) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File must be non-empty and at most 5 MB.")

    lower_head = raw[:4096].lower()
    for sig in SUSPICIOUS_SIGNATURES:
        if sig in raw[:4096] or sig.lower() in lower_head:
            record_audit_log(
                db,
                action="security.blocked_malicious_upload",
                resource_type="institution",
                resource_id=institution_id,
                actor_user_id=current_user.id,
                institution_id=institution_id,
            )
            db.commit()
            raise HTTPException(status_code=400, detail="Upload rejected by security scanner.")

    fname = (file.filename or "").lower()
    ext = "." + fname.rsplit(".", 1)[-1] if "." in fname else ""
    if kind == "logo" and ext not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise HTTPException(status_code=400, detail="Logo must be PNG, JPG, or WEBP.")
    if kind == "accreditation_doc" and ext not in {".pdf", ".png", ".jpg", ".jpeg"}:
        raise HTTPException(status_code=400, detail="Accreditation document must be PDF, PNG, or JPG.")

    expected_headers = ALLOWED_MAGIC.get(ext, ())
    if not any(raw.startswith(h) for h in expected_headers):
        raise HTTPException(status_code=400, detail="File header does not match declared file extension.")

    safe_name = f"{kind}_{secrets.token_hex(8)}{ext}"
    storage.save_bytes(
        f"institutions/{institution_id}/{safe_name}",
        raw,
        content_type=file.content_type or "application/octet-stream",
    )

    asset_ref = f"/storage/institutions/{institution_id}/{safe_name}"
    if kind == "logo":
        inst.logo_url = asset_ref
    else:
        inst.accreditation_doc_url = asset_ref

    record_audit_log(
        db,
        action=f"institution.upload_{kind}",
        resource_type="institution",
        resource_id=institution_id,
        actor_user_id=current_user.id,
        institution_id=institution_id,
        details={"bytes": len(raw), "asset_ref": asset_ref},
    )
    db.commit()
    return {"kind": kind, "asset_url": asset_ref}


class PayoutSettingsPayload(BaseModel):
    paystack_subaccount_code: str | None = Field(default=None, max_length=80)
    flutterwave_subaccount_id: str | None = Field(default=None, max_length=80)
    platform_fee_percent: float | None = Field(default=None, ge=0.0, le=50.0)


@router.get("/{institution_id}/payout-settings")
def get_payout_settings(
    institution_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, current_user, institution_id, allowed_roles={"institution_admin"})
    inst = db.get(Institution, institution_id)
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found.")
    payout = (inst.settings_json or {}).get("payout") or {}
    return {
        "institution_id": inst.id,
        "paystack_subaccount_code": payout.get("paystack_subaccount_code"),
        "flutterwave_subaccount_id": payout.get("flutterwave_subaccount_id"),
        "platform_fee_percent": payout.get("platform_fee_percent", settings.DEFAULT_TRANSCRIPT_PLATFORM_FEE_PERCENT),
    }


@router.patch("/{institution_id}/payout-settings")
def update_payout_settings(
    institution_id: str,
    payload: PayoutSettingsPayload,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, current_user, institution_id, allowed_roles={"institution_admin"})
    inst = db.get(Institution, institution_id)
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found.")

    existing_settings = dict(inst.settings_json or {})
    payout = dict(existing_settings.get("payout") or {})

    if payload.paystack_subaccount_code is not None:
        payout["paystack_subaccount_code"] = payload.paystack_subaccount_code.strip() or None
    if payload.flutterwave_subaccount_id is not None:
        payout["flutterwave_subaccount_id"] = payload.flutterwave_subaccount_id.strip() or None
    if payload.platform_fee_percent is not None:
        if current_user.role not in {"super_admin", "finance_officer"}:
            raise HTTPException(
                status_code=403,
                detail="Only Platform Super Admin or Finance Officer can override platform_fee_percent.",
            )
        payout["platform_fee_percent"] = float(payload.platform_fee_percent)

    existing_settings["payout"] = payout
    inst.settings_json = existing_settings
    record_audit_log(
        db,
        action="institution.update_payout_settings",
        resource_type="institution",
        resource_id=institution_id,
        actor_user_id=current_user.id,
        institution_id=institution_id,
        details=payout,
    )
    db.commit()
    return {
        "institution_id": inst.id,
        "paystack_subaccount_code": payout.get("paystack_subaccount_code"),
        "flutterwave_subaccount_id": payout.get("flutterwave_subaccount_id"),
        "platform_fee_percent": payout.get("platform_fee_percent", settings.DEFAULT_TRANSCRIPT_PLATFORM_FEE_PERCENT),
    }
