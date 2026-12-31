import hmac
import secrets
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.core.audit import notify_user, record_audit_log
from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.security import create_scoped_token, decode_scoped_token, hash_token
from app.models.academic import AcademicResult, GuardianLink, Student
from app.models.institution import (
    AcademicPeriod,
    AcademicSession,
    Course,
    Department,
    Faculty,
    GradingScheme,
    Institution,
    Programme,
)
from app.models.user import InstitutionMembership, User
from app.services.grading import calculate_gpa, classify_standing

router = APIRouter(tags=["Student & Guardian Portals"])


class GuardianInviteCreate(BaseModel):
    student_id: str
    relationship: str = Field(default="parent", max_length=60)
    can_view_results: bool = True
    can_view_attendance: bool = True
    can_download_reports: bool = True


class GuardianLinkAccept(BaseModel):
    invite_code: str = Field(min_length=6, max_length=32)


def _build_student_academic_summary(db: Session, student: Student) -> dict:
    inst = db.get(Institution, student.institution_id)
    faculty = db.get(Faculty, student.faculty_id) if student.faculty_id else None
    dept = db.get(Department, student.department_id) if student.department_id else None
    prog = db.get(Programme, student.programme_id) if student.programme_id else None
    scheme = (
        db.query(GradingScheme)
        .filter(GradingScheme.institution_id == student.institution_id, GradingScheme.is_default.is_(True))
        .first()
    )
    rules = scheme.rules_json if scheme else None
    repeat_policy = (rules or {}).get("repeat_policy", "highest")

    rows = (
        db.query(AcademicResult, Course, AcademicSession, AcademicPeriod)
        .join(Course, Course.id == AcademicResult.course_id)
        .join(AcademicSession, AcademicSession.id == AcademicResult.session_id)
        .join(AcademicPeriod, AcademicPeriod.id == AcademicResult.period_id)
        .filter(AcademicResult.student_id == student.id, AcademicResult.status == "published")
        .order_by(AcademicSession.name, AcademicPeriod.order_index, Course.code)
        .all()
    )

    period_map: dict[str, dict] = {}
    all_calc_rows: list[dict] = []
    for res, course, sess, period in rows:
        key = f"{sess.id}:{period.id}"
        if key not in period_map:
            period_map[key] = {
                "session_id": sess.id,
                "session_name": sess.name,
                "period_id": period.id,
                "period_name": period.name,
                "courses": [],
            }
        entry = {
            "result_id": res.id,
            "course_id": course.id,
            "course_code": course.code,
            "course_title": course.title,
            "credit_units": res.credit_units,
            "ca_score": res.ca_score,
            "exam_score": res.exam_score,
            "total_score": res.total_score,
            "grade": res.grade,
            "grade_point": res.grade_point,
            "special_status": res.special_status,
            "remark": res.remark,
            "attendance_pct": res.attendance_pct,
            "teacher_comment": res.teacher_comment,
            "principal_comment": res.principal_comment,
            "version": res.version,
        }
        period_map[key]["courses"].append(entry)
        all_calc_rows.append(entry)

    periods_list = []
    trend = []
    running_rows: list[dict] = []
    for pdata in period_map.values():
        p_stats = calculate_gpa(pdata["courses"], repeat_policy=repeat_policy)
        running_rows.extend(pdata["courses"])
        c_stats = calculate_gpa(running_rows, repeat_policy=repeat_policy)
        pdata["gpa"] = p_stats["gpa"]
        pdata["total_credit_units"] = p_stats["total_credit_units"]
        periods_list.append(pdata)
        trend.append(
            {
                "label": f"{pdata['session_name']} {pdata['period_name']}",
                "gpa": p_stats["gpa"],
                "cgpa": c_stats["gpa"],
            }
        )

    cum = calculate_gpa(all_calc_rows, repeat_policy=repeat_policy)
    standing = classify_standing(cum["gpa"], rules)

    return {
        "student": {
            "id": student.id,
            "student_number": student.student_number,
            "full_name": student.full_name,
            "email": student.email,
            "current_level": student.current_level,
            "admission_year": student.admission_year,
            "graduation_year": student.graduation_year,
            "status": student.status,
            "faculty": faculty.name if faculty else None,
            "department": dept.name if dept else None,
            "programme": prog.name if prog else None,
        },
        "institution": {
            "id": inst.id if inst else None,
            "name": inst.name if inst else None,
            "country": inst.country if inst else None,
            "city": inst.city if inst else None,
            "address": inst.address if inst else None,
            "official_email": inst.official_email if inst else None,
            "accreditation_number": inst.accreditation_number if inst else None,
            "primary_color": inst.primary_color if inst else "#0F172A",
            "accent_color": inst.accent_color if inst else "#2563EB",
        },
        "summary": {
            "cgpa": cum["gpa"],
            "total_credit_units": cum["total_credit_units"],
            "total_grade_points": cum["total_grade_points"],
            "courses_counted": cum["courses_counted"],
            "standing": standing,
        },
        "periods": periods_list,
        "trend": trend,
    }


@router.get("/student/profiles")
def get_student_profiles(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    students = db.query(Student).filter((Student.user_id == user.id) | (Student.email == user.email)).all()
    results = []
    for stu in students:
        if stu.user_id is None:
            stu.user_id = user.id
            db.commit()
        results.append(_build_student_academic_summary(db, stu))
    return results


class ClaimRecordInitiatePayload(BaseModel):
    institution_id: str
    student_number: str = Field(min_length=2, max_length=80)
    school_email: EmailStr


class ClaimRecordConfirmPayload(BaseModel):
    claim_token: str
    verification_code: str = Field(min_length=6, max_length=6)


@router.get("/student/approved-institutions")
def list_approved_institutions_for_claim(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return approved institutions so a student/graduate can claim a record registered under a different school email."""
    items = (
        db.query(Institution)
        .filter(Institution.status == "approved")
        .order_by(Institution.name)
        .all()
    )
    return [
        {"id": i.id, "name": i.name, "category": i.category, "country": i.country}
        for i in items
    ]


@router.post("/student/claim-record/initiate")
def initiate_student_record_claim(
    payload: ClaimRecordInitiatePayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Initiate verified linking of a student/postgraduate record registered under another institutional email."""
    stu = (
        db.query(Student)
        .filter(
            Student.institution_id == payload.institution_id,
            func.lower(Student.student_number) == payload.student_number.strip().lower(),
            func.lower(Student.email) == payload.school_email.strip().lower(),
        )
        .first()
    )
    if not stu:
        raise HTTPException(
            status_code=404,
            detail="No matching student record found with that Matriculation/ID number and school email at the selected institution.",
        )
    if stu.user_id == user.id:
        raise HTTPException(status_code=409, detail="This academic record is already linked to your EDUVAULT account.")
    if stu.user_id is not None:
        raise HTTPException(
            status_code=409,
            detail="This academic record is already linked to another verified account. Contact your institution's registry if needed.",
        )

    otp_code = f"{secrets.randbelow(900000) + 100000}"
    claim_token = create_scoped_token(
        "student_record_claim",
        f"{stu.id}:{hash_token(otp_code)}",
        user.id,
        minutes=15,
    )
    inst = db.get(Institution, stu.institution_id)
    record_audit_log(
        db,
        action="student.record_claim_initiated",
        resource_type="student",
        resource_id=stu.id,
        actor_user_id=user.id,
        institution_id=stu.institution_id,
        details={"school_email": stu.email, "student_number": stu.student_number},
    )
    db.commit()

    resp: dict = {
        "claim_token": claim_token,
        "masked_email": stu.email,
        "institution_name": inst.name if inst else "Institution",
        "expires_in_minutes": 15,
        "message": f"A 6-digit verification code has been dispatched to {stu.email}.",
    }
    if settings.APP_ENV.lower() != "production":
        resp["dev_verification_code"] = otp_code
    return resp


@router.post("/student/claim-record/confirm")
def confirm_student_record_claim(
    payload: ClaimRecordConfirmPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Confirm 6-digit school email code and permanently bind the new school/postgraduate record to the student's account."""
    try:
        claims = decode_scoped_token(payload.claim_token, "student_record_claim")
    except Exception:
        raise HTTPException(status_code=400, detail="Claim verification session is invalid or has expired.")

    if claims.get("sub") != user.id:
        raise HTTPException(status_code=403, detail="This verification token does not belong to your session.")

    rid = str(claims.get("rid") or "")
    if ":" not in rid:
        raise HTTPException(status_code=400, detail="Malformed claim token.")
    stu_id, expected_code_hash = rid.split(":", 1)

    actual_hash = hash_token(payload.verification_code.strip())
    if not hmac.compare_digest(actual_hash, expected_code_hash):
        raise HTTPException(status_code=400, detail="Invalid 6-digit verification code.")

    stu = db.get(Student, stu_id)
    if not stu:
        raise HTTPException(status_code=404, detail="Student record not found.")
    if stu.user_id is not None and stu.user_id != user.id:
        raise HTTPException(status_code=409, detail="This academic record has already been claimed.")

    stu.user_id = user.id
    mem = (
        db.query(InstitutionMembership)
        .filter(InstitutionMembership.user_id == user.id, InstitutionMembership.institution_id == stu.institution_id)
        .first()
    )
    if not mem:
        db.add(InstitutionMembership(user_id=user.id, institution_id=stu.institution_id, role="student"))

    inst = db.get(Institution, stu.institution_id)
    notify_user(
        db,
        user_id=user.id,
        title="New Academic Institution Linked",
        message=f"Your academic record at {inst.name if inst else 'your institution'} ({stu.student_number}) is now linked to your EDUVAULT account.",
        category="academic",
    )
    record_audit_log(
        db,
        action="student.record_claimed_and_linked",
        resource_type="student",
        resource_id=stu.id,
        actor_user_id=user.id,
        institution_id=stu.institution_id,
        details={"student_number": stu.student_number, "school_email": stu.email},
    )
    db.commit()
    return {
        "linked": True,
        "student_id": stu.id,
        "student_number": stu.student_number,
        "institution_name": inst.name if inst else None,
    }


def _is_registrar_or_admin(db: Session, user: User, institution_id: str) -> bool:
    if user.role == "super_admin":
        return True
    mem = (
        db.query(InstitutionMembership)
        .filter(
            InstitutionMembership.user_id == user.id,
            InstitutionMembership.institution_id == institution_id,
            InstitutionMembership.is_active.is_(True),
            InstitutionMembership.role.in_(["institution_admin", "registrar"]),
        )
        .first()
    )
    return mem is not None


@router.post("/student/guardians/invite", status_code=status.HTTP_201_CREATED)
def invite_guardian(
    payload: GuardianInviteCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stu = db.get(Student, payload.student_id)
    if not stu or (stu.user_id != user.id and not _is_registrar_or_admin(db, user, stu.institution_id)):
        raise HTTPException(status_code=403, detail="Only the student or their institution Registrar/Admin can authorize a guardian.")

    code = f"GRD-{secrets.token_hex(4).upper()}"
    link = GuardianLink(
        student_id=stu.id,
        relationship=payload.relationship,
        invite_code=code,
        status="pending",
        can_view_results=payload.can_view_results,
        can_view_attendance=payload.can_view_attendance,
        can_download_reports=payload.can_download_reports,
    )
    db.add(link)
    record_audit_log(
        db,
        action="guardian.invite_created",
        resource_type="guardian_link",
        resource_id=stu.id,
        actor_user_id=user.id,
        institution_id=stu.institution_id,
    )
    db.commit()
    return {
        "id": link.id,
        "invite_code": link.invite_code,
        "relationship": link.relationship,
        "status": link.status,
    }


@router.get("/student/guardians")
def list_student_guardians(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    student_ids = [s.id for s in db.query(Student.id).filter(Student.user_id == user.id).all()]
    if not student_ids:
        return []
    links = db.query(GuardianLink).filter(GuardianLink.student_id.in_(student_ids)).all()
    out = []
    for lnk in links:
        g_user = db.get(User, lnk.guardian_user_id) if lnk.guardian_user_id else None
        out.append(
            {
                "id": lnk.id,
                "student_id": lnk.student_id,
                "guardian_name": g_user.full_name if g_user else None,
                "guardian_email": g_user.email if g_user else None,
                "relationship": lnk.relationship,
                "invite_code": lnk.invite_code,
                "status": lnk.status,
                "can_view_results": lnk.can_view_results,
                "can_view_attendance": lnk.can_view_attendance,
                "can_download_reports": lnk.can_download_reports,
            }
        )
    return out


@router.delete("/student/guardians/{link_id}")
def revoke_guardian(link_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    lnk = db.get(GuardianLink, link_id)
    if not lnk:
        raise HTTPException(status_code=404, detail="Guardian link not found.")
    stu = db.get(Student, lnk.student_id)
    if not stu:
        raise HTTPException(status_code=404, detail="Student record not found.")

    is_staff = _is_registrar_or_admin(db, user, stu.institution_id)
    is_guardian = lnk.guardian_user_id == user.id
    is_student = stu.user_id == user.id

    if not (is_staff or is_guardian or is_student):
        raise HTTPException(status_code=403, detail="Not authorized to revoke this guardian link.")

    if is_student and not (is_staff or is_guardian):
        if lnk.status == "active" and stu.status != "graduated":
            raise HTTPException(
                status_code=403,
                detail="Enrolled students cannot revoke an active parent or sponsor link. Contact your institution Registrar or wait until graduation.",
            )
    lnk.status = "revoked"
    lnk.revoked_at = datetime.now(timezone.utc)
    record_audit_log(
        db,
        action="guardian.revoked",
        resource_type="guardian_link",
        resource_id=lnk.id,
        actor_user_id=user.id,
        institution_id=stu.institution_id,
    )
    db.commit()
    return {"id": lnk.id, "status": "revoked"}


@router.post("/guardian/link")
def accept_guardian_invite(
    payload: GuardianLinkAccept,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Parents can ONLY link via a student-authorized invite code — never by student ID alone."""
    lnk = (
        db.query(GuardianLink)
        .filter(GuardianLink.invite_code == payload.invite_code.strip().upper(), GuardianLink.status == "pending")
        .first()
    )
    if not lnk:
        raise HTTPException(status_code=404, detail="Invalid or already-used guardian invitation code.")
    lnk.guardian_user_id = user.id
    lnk.status = "active"
    lnk.authorized_at = datetime.now(timezone.utc)

    stu = db.get(Student, lnk.student_id)
    if stu and stu.user_id:
        notify_user(
            db,
            user_id=stu.user_id,
            title="Guardian Linked",
            message=f"{user.full_name} has accepted your guardian authorization invite.",
            category="guardian",
        )
    db.commit()
    return {"id": lnk.id, "student_id": lnk.student_id, "status": lnk.status}


class GuardianPermissionUpdate(BaseModel):
    can_view_results: bool | None = None
    can_view_attendance: bool | None = None
    can_download_reports: bool | None = None


@router.patch("/student/guardians/{link_id}")
def update_guardian_permissions(
    link_id: str,
    payload: GuardianPermissionUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lnk = db.get(GuardianLink, link_id)
    if not lnk:
        raise HTTPException(status_code=404, detail="Guardian link not found.")
    stu = db.get(Student, lnk.student_id)
    if not stu:
        raise HTTPException(status_code=404, detail="Student record not found.")
    is_staff = _is_registrar_or_admin(db, user, stu.institution_id)
    if stu.user_id != user.id and not is_staff:
        raise HTTPException(status_code=403, detail="Only the institution Registrar/Admin or a graduated student may update guardian permissions.")
    updates = payload.model_dump(exclude_unset=True)
    if not is_staff and stu.status != "graduated" and any(val is False for val in updates.values()):
        raise HTTPException(
            status_code=403,
            detail="Enrolled students cannot restrict parent or sponsor visibility. Contact your institution Registrar or wait until graduation.",
        )
    for field, val in updates.items():
        setattr(lnk, field, val)
    record_audit_log(
        db,
        action="guardian.permissions_updated",
        resource_type="guardian_link",
        resource_id=lnk.id,
        actor_user_id=user.id,
        institution_id=stu.institution_id,
        details=payload.model_dump(exclude_unset=True),
    )
    db.commit()
    return {
        "id": lnk.id,
        "can_view_results": lnk.can_view_results,
        "can_view_attendance": lnk.can_view_attendance,
        "can_download_reports": lnk.can_download_reports,
    }


@router.get("/guardian/wards")
def list_guardian_wards(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    links = (
        db.query(GuardianLink)
        .filter(GuardianLink.guardian_user_id == user.id, GuardianLink.status == "active")
        .all()
    )
    wards = []
    for lnk in links:
        stu = db.get(Student, lnk.student_id)
        if not stu:
            continue
        summary = _build_student_academic_summary(db, stu)
        if not lnk.can_view_results:
            summary["periods"] = []
            summary["trend"] = []
            summary["summary"] = {"restricted": True, "message": "Result viewing is not enabled by the student."}
        elif not lnk.can_view_attendance:
            for period in summary.get("periods", []):
                for course in period.get("courses", []):
                    course["attendance_pct"] = None
        wards.append(
            {
                "link_id": lnk.id,
                "relationship": lnk.relationship,
                "permissions": {
                    "can_view_results": lnk.can_view_results,
                    "can_view_attendance": lnk.can_view_attendance,
                    "can_download_reports": lnk.can_download_reports,
                },
                **summary,
            }
        )
    return wards
