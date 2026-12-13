from datetime import date
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from app.api.v1.portals import _build_student_academic_summary
from app.core.audit import notify_user, record_audit_log
from app.core.database import get_db
from app.core.deps import assert_institution_access, get_current_user
from app.models.academic import AcademicResult, CourseRegistration, Student
from app.models.credential import Credential, TranscriptRequest
from app.models.institution import AcademicPeriod, AcademicSession, Course, Department, Faculty, GradingScheme, Programme
from app.models.user import InstitutionMembership, User
from app.services.bulk_import import parse_tabular_file, validate_student_import_rows
from app.services.grading import calculate_gpa, classify_standing

router = APIRouter(prefix="/institutions/{institution_id}/students", tags=["Students"])

STAFF_ROLES = {"institution_admin", "lecturer", "exam_officer", "registrar"}
MANAGE_ROLES = {"institution_admin", "exam_officer", "registrar"}


class StudentCreate(BaseModel):
    student_number: str = Field(min_length=2, max_length=80)
    full_name: str = Field(min_length=2, max_length=255)
    email: EmailStr
    date_of_birth: date | None = None
    gender: str | None = None
    faculty_id: str | None = None
    department_id: str | None = None
    programme_id: str | None = None
    current_level: str = "100"
    admission_year: int = 2025
    is_imported_historical: bool = False


class StudentUpdate(BaseModel):
    full_name: str | None = None
    faculty_id: str | None = None
    department_id: str | None = None
    programme_id: str | None = None
    current_level: str | None = None
    status: str | None = Field(default=None, pattern="^(active|graduated|transferred|withdrawn|suspended)$")
    graduation_year: int | None = None
    status_note: str | None = Field(default=None, max_length=500)


class CourseRegistrationCreate(BaseModel):
    course_id: str
    session_id: str
    period_id: str


class BulkCommitPayload(BaseModel):
    rows: list[dict]
    is_imported_historical: bool = False


def _resolve_hierarchy_links(
    db: Session,
    institution_id: str,
    faculty_id: str | None,
    department_id: str | None,
    programme_id: str | None,
) -> tuple[str | None, str | None, str | None]:
    prog = (
        db.query(Programme).filter(Programme.id == programme_id, Programme.institution_id == institution_id).first()
        if programme_id
        else None
    )
    if prog and not department_id and prog.department_id:
        department_id = prog.department_id
    dept = (
        db.query(Department).filter(Department.id == department_id, Department.institution_id == institution_id).first()
        if department_id
        else None
    )
    if dept and not faculty_id and dept.faculty_id:
        faculty_id = dept.faculty_id
    return faculty_id, department_id, programme_id


def _serialize_student(
    s: Student,
    fac_map: dict[str, Faculty] | None = None,
    dept_map: dict[str, Department] | None = None,
    prog_map: dict[str, Programme] | None = None,
) -> dict:
    fac = fac_map.get(s.faculty_id) if (fac_map and s.faculty_id) else None
    dept = dept_map.get(s.department_id) if (dept_map and s.department_id) else None
    if not fac and dept and dept.faculty_id and fac_map:
        fac = fac_map.get(dept.faculty_id)
    prog = prog_map.get(s.programme_id) if (prog_map and s.programme_id) else None
    return {
        "id": s.id,
        "institution_id": s.institution_id,
        "user_id": s.user_id,
        "student_number": s.student_number,
        "full_name": s.full_name,
        "email": s.email,
        "date_of_birth": s.date_of_birth.isoformat() if s.date_of_birth else None,
        "gender": s.gender,
        "faculty_id": fac.id if fac else s.faculty_id,
        "faculty_name": fac.name if fac else None,
        "faculty_code": fac.code if fac else None,
        "department_id": s.department_id,
        "department_name": dept.name if dept else None,
        "department_code": dept.code if dept else None,
        "programme_id": s.programme_id,
        "programme_name": prog.name if prog else None,
        "programme_code": prog.code if prog else None,
        "current_level": s.current_level,
        "admission_year": s.admission_year,
        "graduation_year": s.graduation_year,
        "status": s.status,
        "is_imported_historical": s.is_imported_historical,
    }


@router.get("")
def list_students(
    institution_id: str,
    search: str | None = None,
    faculty_id: str | None = None,
    department_id: str | None = None,
    programme_id: str | None = None,
    level: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    membership = assert_institution_access(db, user, institution_id, allowed_roles=STAFF_ROLES)
    q = db.query(Student).filter(Student.institution_id == institution_id)
    if membership and membership.role == "lecturer":
        assigned_courses = (
            db.query(Course)
            .filter(Course.institution_id == institution_id, Course.lecturer_user_id == user.id)
            .all()
        )
        if not assigned_courses:
            return []
        assigned_course_ids = [c.id for c in assigned_courses]
        assigned_dept_ids = {c.department_id for c in assigned_courses if c.department_id}
        assigned_prog_ids = {c.programme_id for c in assigned_courses if c.programme_id}
        enrolled_or_scored_ids = {
            r.student_id
            for r in db.query(CourseRegistration.student_id).filter(CourseRegistration.course_id.in_(assigned_course_ids)).all()
        } | {
            r.student_id
            for r in db.query(AcademicResult.student_id).filter(AcademicResult.course_id.in_(assigned_course_ids)).all()
        }
        conds = []
        if assigned_dept_ids:
            conds.append(Student.department_id.in_(assigned_dept_ids))
        if assigned_prog_ids:
            conds.append(Student.programme_id.in_(assigned_prog_ids))
        if enrolled_or_scored_ids:
            conds.append(Student.id.in_(enrolled_or_scored_ids))
        if conds:
            from sqlalchemy import or_

            q = q.filter(or_(*conds))
    if faculty_id:
        dept_ids_in_fac = [
            d.id for d in db.query(Department.id).filter(Department.institution_id == institution_id, Department.faculty_id == faculty_id).all()
        ]
        if dept_ids_in_fac:
            q = q.filter((Student.faculty_id == faculty_id) | (Student.department_id.in_(dept_ids_in_fac)))
        else:
            q = q.filter(Student.faculty_id == faculty_id)
    if department_id:
        q = q.filter(Student.department_id == department_id)
    if programme_id:
        q = q.filter(Student.programme_id == programme_id)
    if level:
        q = q.filter(Student.current_level == level)
    if search:
        pattern = f"%{search.strip()}%"
        q = q.filter(
            (Student.full_name.ilike(pattern))
            | (Student.student_number.ilike(pattern))
            | (Student.email.ilike(pattern))
        )
    fac_map = {f.id: f for f in db.query(Faculty).filter(Faculty.institution_id == institution_id).all()}
    dept_map = {d.id: d for d in db.query(Department).filter(Department.institution_id == institution_id).all()}
    prog_map = {p.id: p for p in db.query(Programme).filter(Programme.institution_id == institution_id).all()}
    return [_serialize_student(s, fac_map, dept_map, prog_map) for s in q.order_by(Student.created_at.desc()).all()]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_student(
    institution_id: str,
    payload: StudentCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=MANAGE_ROLES)
    existing = (
        db.query(Student)
        .filter(Student.institution_id == institution_id, Student.student_number == payload.student_number.strip())
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="A student with this student number already exists.")

    email = payload.email.lower().strip()
    existing_user = db.query(User).filter(User.email == email).first()
    fac_id, dept_id, prog_id = _resolve_hierarchy_links(
        db, institution_id, payload.faculty_id, payload.department_id, payload.programme_id
    )

    stu = Student(
        institution_id=institution_id,
        user_id=existing_user.id if existing_user else None,
        student_number=payload.student_number.strip(),
        full_name=payload.full_name.strip(),
        email=email,
        date_of_birth=payload.date_of_birth,
        gender=payload.gender,
        faculty_id=fac_id,
        department_id=dept_id,
        programme_id=prog_id,
        current_level=payload.current_level,
        admission_year=payload.admission_year,
        is_imported_historical=payload.is_imported_historical,
    )
    db.add(stu)
    db.flush()

    if existing_user:
        mem = (
            db.query(InstitutionMembership)
            .filter(InstitutionMembership.user_id == existing_user.id, InstitutionMembership.institution_id == institution_id)
            .first()
        )
        if not mem:
            db.add(InstitutionMembership(user_id=existing_user.id, institution_id=institution_id, role="student"))

    record_audit_log(
        db,
        action="student.register",
        resource_type="student",
        resource_id=stu.id,
        actor_user_id=user.id,
        institution_id=institution_id,
    )
    db.commit()
    return _serialize_student(stu)


@router.get("/{student_id}")
def get_student(
    institution_id: str,
    student_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=STAFF_ROLES)
    stu = db.query(Student).filter(Student.id == student_id, Student.institution_id == institution_id).first()
    if not stu:
        raise HTTPException(status_code=404, detail="Student not found in this institution.")
    return _serialize_student(stu)


@router.patch("/{student_id}")
def update_student(
    institution_id: str,
    student_id: str,
    payload: StudentUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=MANAGE_ROLES)
    stu = db.query(Student).filter(Student.id == student_id, Student.institution_id == institution_id).first()
    if not stu:
        raise HTTPException(status_code=404, detail="Student not found.")
    prev_status = stu.status
    updates = payload.model_dump(exclude_unset=True)
    status_note = updates.pop("status_note", None)
    for k, v in updates.items():
        setattr(stu, k, v)
    stu.faculty_id, stu.department_id, stu.programme_id = _resolve_hierarchy_links(
        db, institution_id, stu.faculty_id, stu.department_id, stu.programme_id
    )
    if payload.status and payload.status != prev_status:
        record_audit_log(
            db,
            action="student.status_changed",
            resource_type="student",
            resource_id=stu.id,
            actor_user_id=user.id,
            institution_id=institution_id,
            details={"previous_status": prev_status, "new_status": payload.status, "note": status_note},
        )
        if stu.user_id:
            status_labels = {
                "transferred": "marked as Transferred in good standing (prior results remain permanently accessible for transfer transcripts)",
                "withdrawn": "marked as Withdrawn from active enrollment",
                "graduated": "conferred as Graduated",
                "suspended": "placed on Academic/Administrative Suspension",
                "active": "restored to Active enrollment",
            }
            notify_user(
                db,
                user_id=stu.user_id,
                title=f"Enrollment Status Updated: {payload.status.capitalize()}",
                message=f"Your student record ({stu.student_number}) has been {status_labels.get(payload.status, payload.status)}.",
                category="academic",
            )
    db.commit()
    return _serialize_student(stu)


@router.post("/import/preview")
async def preview_student_import(
    institution_id: str,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=MANAGE_ROLES)
    content = await file.read()
    rows = parse_tabular_file(file.filename or "upload.csv", content)
    existing_numbers = {
        s.student_number for s in db.query(Student.student_number).filter(Student.institution_id == institution_id).all()
    }
    return validate_student_import_rows(rows, existing_numbers)


@router.post("/import/commit", status_code=status.HTTP_201_CREATED)
def commit_student_import(
    institution_id: str,
    payload: BulkCommitPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=MANAGE_ROLES)
    existing_numbers = {
        s.student_number for s in db.query(Student.student_number).filter(Student.institution_id == institution_id).all()
    }
    fac_by_code = {
        f.code.upper(): f for f in db.query(Faculty).filter(Faculty.institution_id == institution_id).all()
    }
    dept_by_code = {
        d.code.upper(): d for d in db.query(Department).filter(Department.institution_id == institution_id).all()
    }
    prog_by_code = {
        p.code.upper(): p for p in db.query(Programme).filter(Programme.institution_id == institution_id).all()
    }
    imported = 0
    for row in payload.rows:
        num = str(row.get("student_number", "")).strip()
        if not num or num in existing_numbers:
            continue
        email = str(row.get("email", "")).strip().lower()
        existing_user = db.query(User).filter(User.email == email).first()
        f_code = str(row.get("faculty_code") or "").strip().upper()
        d_code = str(row.get("department_code") or "").strip().upper()
        p_code = str(row.get("programme_code") or "").strip().upper()
        fac_id = fac_by_code[f_code].id if f_code in fac_by_code else row.get("faculty_id")
        dept_id = dept_by_code[d_code].id if d_code in dept_by_code else row.get("department_id")
        prog_id = prog_by_code[p_code].id if p_code in prog_by_code else row.get("programme_id")
        fac_id, dept_id, prog_id = _resolve_hierarchy_links(db, institution_id, fac_id, dept_id, prog_id)
        stu = Student(
            institution_id=institution_id,
            user_id=existing_user.id if existing_user else None,
            student_number=num,
            full_name=str(row.get("full_name", "")).strip(),
            email=email,
            faculty_id=fac_id,
            department_id=dept_id,
            programme_id=prog_id,
            current_level=str(row.get("current_level", "100")),
            admission_year=int(row.get("admission_year", 2025)),
            gender=row.get("gender"),
            is_imported_historical=payload.is_imported_historical,
        )
        db.add(stu)
        existing_numbers.add(num)
        imported += 1

    record_audit_log(
        db,
        action="student.bulk_import",
        resource_type="student",
        actor_user_id=user.id,
        institution_id=institution_id,
        details={"imported_count": imported, "historical": payload.is_imported_historical},
    )
    db.commit()
    return {"imported_count": imported}


@router.post("/{student_id}/registrations", status_code=status.HTTP_201_CREATED)
def register_course(
    institution_id: str,
    student_id: str,
    payload: CourseRegistrationCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=MANAGE_ROLES | {"student"})
    reg = CourseRegistration(
        institution_id=institution_id,
        student_id=student_id,
        course_id=payload.course_id,
        session_id=payload.session_id,
        period_id=payload.period_id,
    )
    db.add(reg)
    db.commit()
    return {"id": reg.id, "student_id": student_id, "course_id": payload.course_id, "status": reg.status}


@router.get("/import/template", response_class=PlainTextResponse)
def download_student_import_template(institution_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assert_institution_access(db, user, institution_id, allowed_roles=MANAGE_ROLES)
    csv_text = (
        "student_number,full_name,email,current_level,admission_year,gender,faculty_code,department_code,programme_code\n"
        "STU/2026/001,Jane Doe,jane.doe@institution.edu,100,2026,Female,FEC,CSC,BSCS\n"
    )
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="eduvault_students_template.csv"'},
    )


@router.get("/{student_id}/academic-record")
def get_student_academic_record(
    institution_id: str,
    student_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Comprehensive student academic dossier for institutional administrators, registrars, exam officers, and lecturers."""
    membership = assert_institution_access(db, user, institution_id, allowed_roles=STAFF_ROLES)
    stu = db.query(Student).filter(Student.id == student_id, Student.institution_id == institution_id).first()
    if not stu:
        raise HTTPException(status_code=404, detail="Student not found in this institution.")

    summary_payload = _build_student_academic_summary(db, stu)

    res_q = (
        db.query(AcademicResult, Course, AcademicSession, AcademicPeriod)
        .join(Course, Course.id == AcademicResult.course_id)
        .join(AcademicSession, AcademicSession.id == AcademicResult.session_id)
        .join(AcademicPeriod, AcademicPeriod.id == AcademicResult.period_id)
        .filter(AcademicResult.institution_id == institution_id, AcademicResult.student_id == stu.id)
    )
    if membership and membership.role == "lecturer":
        res_q = res_q.filter(Course.lecturer_user_id == user.id)

    all_results = []
    for r, c, sess, per in res_q.order_by(AcademicSession.name.desc(), AcademicPeriod.order_index, Course.code).all():
        all_results.append(
            {
                "id": r.id,
                "course_id": c.id,
                "course_code": c.code,
                "course_title": c.title,
                "session_id": sess.id,
                "session_name": sess.name,
                "period_id": per.id,
                "period_name": per.name,
                "credit_units": r.credit_units,
                "ca_score": r.ca_score,
                "exam_score": r.exam_score,
                "total_score": r.total_score,
                "grade": r.grade,
                "grade_point": r.grade_point,
                "remark": r.remark,
                "attendance_pct": r.attendance_pct,
                "teacher_comment": r.teacher_comment,
                "principal_comment": r.principal_comment,
                "status": r.status,
                "version": r.version,
                "published_at": r.published_at.isoformat() if r.published_at else None,
            }
        )

    eligibility = check_graduation_eligibility(institution_id=institution_id, student_id=student_id, user=user, db=db)

    credentials = []
    transcript_requests = []
    if not membership or membership.role in {"institution_admin", "registrar", "exam_officer"}:
        creds = (
            db.query(Credential)
            .filter(Credential.institution_id == institution_id, Credential.student_id == stu.id)
            .order_by(Credential.issued_at.desc())
            .all()
        )
        credentials = [
            {
                "id": cr.id,
                "credential_type": cr.credential_type,
                "document_ref": cr.document_ref,
                "verification_code": cr.verification_code,
                "status": cr.status,
                "version": cr.version,
                "issued_at": cr.issued_at.isoformat() if cr.issued_at else None,
            }
            for cr in creds
        ]
        t_reqs = (
            db.query(TranscriptRequest)
            .filter(TranscriptRequest.institution_id == institution_id, TranscriptRequest.student_id == stu.id)
            .order_by(TranscriptRequest.created_at.desc())
            .all()
        )
        transcript_requests = [
            {
                "id": tr.id,
                "transcript_type": tr.transcript_type,
                "purpose": tr.purpose,
                "payment_status": tr.payment_status,
                "status": tr.status,
                "credential_id": tr.credential_id,
                "created_at": tr.created_at.isoformat() if tr.created_at else None,
            }
            for tr in t_reqs
        ]

    return {
        **summary_payload,
        "all_results": all_results,
        "graduation_eligibility": eligibility,
        "credentials": credentials,
        "transcript_requests": transcript_requests,
    }


@router.get("/{student_id}/graduation-eligibility")
def check_graduation_eligibility(
    institution_id: str,
    student_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=STAFF_ROLES | {"student"})
    stu = db.query(Student).filter(Student.id == student_id, Student.institution_id == institution_id).first()
    if not stu:
        raise HTTPException(status_code=404, detail="Student not found.")

    prog = db.get(Programme, stu.programme_id) if stu.programme_id else None
    scheme = (
        db.query(GradingScheme)
        .filter(GradingScheme.institution_id == institution_id, GradingScheme.is_default.is_(True))
        .first()
    )
    pass_mark = scheme.pass_mark if scheme else 50.0
    rules = scheme.rules_json if scheme else None

    published = (
        db.query(AcademicResult)
        .filter(AcademicResult.institution_id == institution_id, AcademicResult.student_id == stu.id, AcademicResult.status == "published")
        .all()
    )
    passed_rows = [
        {"course_id": r.course_id, "credit_units": r.credit_units, "grade_point": r.grade_point, "special_status": r.special_status}
        for r in published
        if r.total_score >= pass_mark and not r.special_status
    ]
    all_rows = [
        {"course_id": r.course_id, "credit_units": r.credit_units, "grade_point": r.grade_point, "special_status": r.special_status}
        for r in published
    ]
    unresolved_failures = sum(1 for r in published if r.total_score < pass_mark and r.course_id not in {p["course_id"] for p in passed_rows})

    earned_credits = calculate_gpa(passed_rows, repeat_policy=(rules or {}).get("repeat_policy", "highest"))["total_credit_units"]
    cum = calculate_gpa(all_rows, repeat_policy=(rules or {}).get("repeat_policy", "highest"))
    min_req = float(prog.min_credits_graduation) if prog else 120.0
    eligible = earned_credits >= min_req and unresolved_failures == 0

    return {
        "student_id": stu.id,
        "student_name": stu.full_name,
        "programme": prog.name if prog else None,
        "required_credits": min_req,
        "earned_credits": earned_credits,
        "unresolved_failed_courses": unresolved_failures,
        "cgpa": cum["gpa"],
        "degree_classification": classify_standing(cum["gpa"], rules),
        "eligible": eligible,
    }
