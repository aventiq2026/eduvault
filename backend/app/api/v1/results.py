from datetime import datetime, timezone
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.api.v1.institutions import resolve_delegation_policy
from app.core.audit import notify_user, record_audit_log
from app.core.database import get_db
from app.core.deps import assert_institution_access, get_current_user
from app.models.academic import AcademicResult, CourseRegistration, GuardianLink, ResultCorrection, Student
from app.models.institution import Course, Department, GradingScheme, Institution
from app.models.user import User
from app.services.bulk_import import parse_tabular_file
from app.services.grading import evaluate_score

router = APIRouter(prefix="/institutions/{institution_id}/results", tags=["Results & Workflow"])

STAFF_ROLES = {"institution_admin", "hod", "lecturer", "exam_officer", "registrar"}
REVIEW_ROLES = {"institution_admin", "hod", "exam_officer", "registrar"}
PUBLISH_ROLES = {"institution_admin", "registrar"}


def _assert_hod_review_allowed(db: Session, institution_id: str, membership_role: str | None) -> None:
    if membership_role == "hod":
        inst = db.get(Institution, institution_id)
        if inst and not resolve_delegation_policy(inst).get("hod_can_review_results", True):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="HOD result review is disabled under this institution's delegation policy.",
            )


class ResultEntryPayload(BaseModel):
    student_id: str
    course_id: str
    session_id: str
    period_id: str
    ca_score: float = Field(default=0.0, ge=0.0, le=100.0)
    exam_score: float = Field(default=0.0, ge=0.0, le=100.0)
    special_status: str | None = None
    teacher_comment: str | None = None
    principal_comment: str | None = None
    attendance_pct: float | None = Field(default=None, ge=0.0, le=100.0)


class BatchIdsPayload(BaseModel):
    result_ids: list[str]


class ReviewDecisionPayload(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    reason: str | None = None


class BatchReviewPayload(BaseModel):
    result_ids: list[str]
    decision: str = Field(pattern="^(approve|reject)$")
    reason: str | None = None


class CorrectionRequestPayload(BaseModel):
    proposed_ca_score: float = Field(ge=0.0, le=100.0)
    proposed_exam_score: float = Field(ge=0.0, le=100.0)
    justification: str = Field(min_length=5, max_length=1000)


class CorrectionDecisionPayload(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")


def _get_default_rules(db: Session, institution_id: str) -> dict | None:
    scheme = (
        db.query(GradingScheme)
        .filter(GradingScheme.institution_id == institution_id, GradingScheme.is_default.is_(True))
        .first()
    )
    return scheme.rules_json if scheme else None


def _serialize_result(r: AcademicResult, student: Student | None = None, course: Course | None = None) -> dict:
    return {
        "id": r.id,
        "institution_id": r.institution_id,
        "student_id": r.student_id,
        "student_name": student.full_name if student else None,
        "student_number": student.student_number if student else None,
        "student_level": student.current_level if student else None,
        "faculty_id": student.faculty_id if student else None,
        "department_id": student.department_id if student else (course.department_id if course else None),
        "programme_id": student.programme_id if student else (course.programme_id if course else None),
        "course_id": r.course_id,
        "course_code": course.code if course else None,
        "course_title": course.title if course else None,
        "session_id": r.session_id,
        "period_id": r.period_id,
        "ca_score": r.ca_score,
        "exam_score": r.exam_score,
        "total_score": r.total_score,
        "grade": r.grade,
        "grade_point": r.grade_point,
        "credit_units": r.credit_units,
        "special_status": r.special_status,
        "remark": r.remark,
        "teacher_comment": r.teacher_comment,
        "principal_comment": r.principal_comment,
        "attendance_pct": r.attendance_pct,
        "status": r.status,
        "rejection_reason": r.rejection_reason,
        "version": r.version,
        "published_at": r.published_at.isoformat() if r.published_at else None,
    }


@router.get("")
def list_results(
    institution_id: str,
    session_id: str | None = None,
    period_id: str | None = None,
    course_id: str | None = None,
    faculty_id: str | None = None,
    department_id: str | None = None,
    programme_id: str | None = None,
    level: str | None = None,
    student_id: str | None = None,
    status_filter: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    membership = assert_institution_access(db, user, institution_id, allowed_roles=STAFF_ROLES)
    q = (
        db.query(AcademicResult, Student, Course)
        .join(Student, Student.id == AcademicResult.student_id)
        .join(Course, Course.id == AcademicResult.course_id)
        .filter(AcademicResult.institution_id == institution_id)
    )
    if membership and membership.role == "lecturer":
        q = q.filter(Course.lecturer_user_id == user.id)
    elif membership and membership.role == "hod" and membership.department_id:
        q = q.filter(Course.department_id == membership.department_id)
    if session_id:
        q = q.filter(AcademicResult.session_id == session_id)
    if period_id:
        q = q.filter(AcademicResult.period_id == period_id)
    if course_id:
        q = q.filter(AcademicResult.course_id == course_id)
    if faculty_id:
        dept_ids = [
            d.id for d in db.query(Department.id).filter(Department.institution_id == institution_id, Department.faculty_id == faculty_id).all()
        ]
        if dept_ids:
            q = q.filter((Student.faculty_id == faculty_id) | (Student.department_id.in_(dept_ids)) | (Course.department_id.in_(dept_ids)))
        else:
            q = q.filter(Student.faculty_id == faculty_id)
    if department_id:
        q = q.filter((Student.department_id == department_id) | (Course.department_id == department_id))
    if programme_id:
        q = q.filter((Student.programme_id == programme_id) | (Course.programme_id == programme_id))
    if level:
        q = q.filter(Student.current_level == level)
    if student_id:
        q = q.filter(AcademicResult.student_id == student_id)
    if status_filter:
        q = q.filter(AcademicResult.status == status_filter)
    return [_serialize_result(r, s, c) for r, s, c in q.order_by(AcademicResult.updated_at.desc()).all()]


@router.post("", status_code=status.HTTP_201_CREATED)
def upsert_draft_result(
    institution_id: str,
    payload: ResultEntryPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    membership = assert_institution_access(db, user, institution_id, allowed_roles=STAFF_ROLES)
    total = round(payload.ca_score + payload.exam_score, 2)
    if total > 100.0:
        raise HTTPException(status_code=400, detail="Combined CA and Exam score cannot exceed 100.")

    course = db.query(Course).filter(Course.id == payload.course_id, Course.institution_id == institution_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found in this institution.")

    if membership and membership.role == "lecturer" and course.lecturer_user_id != user.id:
        raise HTTPException(
            status_code=403,
            detail="Lecturers may only enter or edit examination scores for courses assigned to them.",
        )

    student = db.query(Student).filter(Student.id == payload.student_id, Student.institution_id == institution_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found in this institution.")
    if student.status in {"transferred", "withdrawn", "graduated"}:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot record new examination scores for a student whose enrollment status is '{student.status}'.",
        )

    rules = _get_default_rules(db, institution_id)
    grade, gp, remark = evaluate_score(total, rules, payload.special_status)

    existing = (
        db.query(AcademicResult)
        .filter(
            AcademicResult.institution_id == institution_id,
            AcademicResult.student_id == payload.student_id,
            AcademicResult.course_id == payload.course_id,
            AcademicResult.session_id == payload.session_id,
            AcademicResult.period_id == payload.period_id,
        )
        .first()
    )
    if existing:
        if existing.status == "published":
            raise HTTPException(
                status_code=409,
                detail="Published results cannot be overwritten directly. Submit a formal Result Correction Request.",
            )
        existing.ca_score = payload.ca_score
        existing.exam_score = payload.exam_score
        existing.total_score = total
        existing.grade = grade
        existing.grade_point = gp
        existing.credit_units = course.credit_units
        existing.special_status = payload.special_status
        existing.remark = remark
        existing.teacher_comment = payload.teacher_comment
        existing.principal_comment = payload.principal_comment
        existing.attendance_pct = payload.attendance_pct
        if existing.status == "rejected":
            existing.status = "draft"
            existing.rejection_reason = None
        record = existing
    else:
        record = AcademicResult(
            institution_id=institution_id,
            student_id=payload.student_id,
            course_id=payload.course_id,
            session_id=payload.session_id,
            period_id=payload.period_id,
            ca_score=payload.ca_score,
            exam_score=payload.exam_score,
            total_score=total,
            grade=grade,
            grade_point=gp,
            credit_units=course.credit_units,
            special_status=payload.special_status,
            remark=remark,
            teacher_comment=payload.teacher_comment,
            principal_comment=payload.principal_comment,
            attendance_pct=payload.attendance_pct,
            status="draft",
        )
        db.add(record)

    db.commit()
    return _serialize_result(record, student, course)


@router.post("/submit")
def submit_results_for_review(
    institution_id: str,
    payload: BatchIdsPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    membership = assert_institution_access(db, user, institution_id, allowed_roles=STAFF_ROLES)
    q = db.query(AcademicResult).filter(
        AcademicResult.institution_id == institution_id,
        AcademicResult.id.in_(payload.result_ids),
        AcademicResult.status.in_(["draft", "rejected"]),
    )
    if membership and membership.role == "lecturer":
        assigned_ids = [c.id for c in db.query(Course.id).filter(Course.institution_id == institution_id, Course.lecturer_user_id == user.id).all()]
        q = q.filter(AcademicResult.course_id.in_(assigned_ids)) if assigned_ids else q.filter(False)
    rows = q.all()
    for r in rows:
        if membership and membership.role == "hod" and membership.department_id:
            course = db.get(Course, r.course_id)
            if not course or course.department_id != membership.department_id:
                continue
        r.status = "submitted"
        r.submitted_by = user.id
        r.rejection_reason = None
    record_audit_log(
        db,
        action="results.submit",
        resource_type="academic_result",
        actor_user_id=user.id,
        institution_id=institution_id,
        details={"count": len(rows)},
    )
    db.commit()
    return {"submitted_count": len(rows)}


@router.post("/bulk-import", status_code=status.HTTP_201_CREATED)
async def bulk_import_scores(
    institution_id: str,
    course_id: str,
    session_id: str,
    period_id: str,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Bulk upload CA & Examination scores via CSV or XLSX with bounds and anomaly validation."""
    membership = assert_institution_access(db, user, institution_id, allowed_roles=STAFF_ROLES)
    course = db.query(Course).filter(Course.id == course_id, Course.institution_id == institution_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found in this institution.")
    if membership and membership.role == "lecturer" and course.lecturer_user_id != user.id:
        raise HTTPException(status_code=403, detail="Lecturers may only upload scores for courses assigned to them.")

    raw_rows = parse_tabular_file(file.filename or "scores.csv", await file.read())
    rules = _get_default_rules(db, institution_id)
    saved = 0
    errors: list[dict] = []

    for idx, row in enumerate(raw_rows, start=2):
        s_num = str(row.get("student_number") or row.get("matric_number") or "").strip()
        stu = db.query(Student).filter(Student.institution_id == institution_id, Student.student_number == s_num).first()
        if not stu:
            errors.append({"row": idx, "student_number": s_num, "error": "Student not found"})
            continue
        try:
            ca = float(row.get("ca_score") or 0.0)
            exam = float(row.get("exam_score") or 0.0)
        except (TypeError, ValueError):
            errors.append({"row": idx, "student_number": s_num, "error": "Non-numeric score"})
            continue
        total = round(ca + exam, 2)
        if ca < 0 or exam < 0 or total > 100.0:
            errors.append({"row": idx, "student_number": s_num, "error": f"Invalid score bounds (total={total})"})
            continue

        special = str(row.get("special_status") or "").strip().upper() or None
        grade, gp, remark = evaluate_score(total, rules, special)
        existing = (
            db.query(AcademicResult)
            .filter(
                AcademicResult.institution_id == institution_id,
                AcademicResult.student_id == stu.id,
                AcademicResult.course_id == course.id,
                AcademicResult.session_id == session_id,
                AcademicResult.period_id == period_id,
            )
            .first()
        )
        if existing and existing.status == "published":
            errors.append({"row": idx, "student_number": s_num, "error": "Published result cannot be overwritten"})
            continue
        if existing:
            existing.ca_score = ca
            existing.exam_score = exam
            existing.total_score = total
            existing.grade = grade
            existing.grade_point = gp
            existing.remark = remark
            existing.special_status = special
        else:
            db.add(
                AcademicResult(
                    institution_id=institution_id,
                    student_id=stu.id,
                    course_id=course.id,
                    session_id=session_id,
                    period_id=period_id,
                    ca_score=ca,
                    exam_score=exam,
                    total_score=total,
                    grade=grade,
                    grade_point=gp,
                    credit_units=course.credit_units,
                    special_status=special,
                    remark=remark,
                    status="draft",
                )
            )
        saved += 1

    record_audit_log(
        db,
        action="results.bulk_import",
        resource_type="academic_result",
        actor_user_id=user.id,
        institution_id=institution_id,
        details={"course_id": course_id, "saved_count": saved, "error_count": len(errors)},
    )
    db.commit()
    return {"saved_count": saved, "error_count": len(errors), "errors": errors}


@router.post("/{result_id}/review")
def review_result_exam_officer(
    institution_id: str,
    result_id: str,
    payload: ReviewDecisionPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    membership = assert_institution_access(db, user, institution_id, allowed_roles=REVIEW_ROLES)
    _assert_hod_review_allowed(db, institution_id, membership.role if membership else None)
    r = db.query(AcademicResult).filter(AcademicResult.id == result_id, AcademicResult.institution_id == institution_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Result not found.")
    if membership and membership.role == "hod" and membership.department_id:
        course = db.get(Course, r.course_id)
        if not course or course.department_id != membership.department_id:
            raise HTTPException(status_code=403, detail="HOD can only review results in their assigned department.")
    if payload.decision == "approve":
        r.status = "exam_officer_approved"
        r.approved_by_exam_officer = user.id
        r.rejection_reason = None
    else:
        r.status = "rejected"
        r.rejection_reason = payload.reason or "Rejected during review"
    record_audit_log(
        db,
        action=f"results.exam_officer_{payload.decision}",
        resource_type="academic_result",
        resource_id=r.id,
        actor_user_id=user.id,
        institution_id=institution_id,
    )
    db.commit()
    return _serialize_result(r)


@router.post("/review-batch")
def review_results_batch_exam_officer(
    institution_id: str,
    payload: BatchReviewPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    membership = assert_institution_access(db, user, institution_id, allowed_roles=REVIEW_ROLES)
    _assert_hod_review_allowed(db, institution_id, membership.role if membership else None)
    rows = (
        db.query(AcademicResult)
        .filter(
            AcademicResult.institution_id == institution_id,
            AcademicResult.id.in_(payload.result_ids),
            AcademicResult.status == "submitted",
        )
        .all()
    )
    for r in rows:
        if membership and membership.role == "hod" and membership.department_id:
            course = db.get(Course, r.course_id)
            if not course or course.department_id != membership.department_id:
                continue
        if payload.decision == "approve":
            r.status = "exam_officer_approved"
            r.approved_by_exam_officer = user.id
            r.rejection_reason = None
        else:
            r.status = "rejected"
            r.rejection_reason = payload.reason or "Returned by Examination Officer for score verification"
    record_audit_log(
        db,
        action=f"results.exam_officer_batch_{payload.decision}",
        resource_type="academic_result",
        actor_user_id=user.id,
        institution_id=institution_id,
        details={"count": len(rows), "reason": payload.reason},
    )
    db.commit()
    return {"processed_count": len(rows), "decision": payload.decision}


@router.post("/{result_id}/approve")
def approve_result_registrar(
    institution_id: str,
    result_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=PUBLISH_ROLES)
    r = db.query(AcademicResult).filter(AcademicResult.id == result_id, AcademicResult.institution_id == institution_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Result not found.")
    if membership and membership.role == "hod" and membership.department_id:
        course = db.get(Course, r.course_id)
        if not course or course.department_id != membership.department_id:
            raise HTTPException(status_code=403, detail="HOD can only review results in their assigned department.")
    r.status = "registrar_approved"
    r.approved_by_registrar = user.id
    record_audit_log(
        db,
        action="results.registrar_approve",
        resource_type="academic_result",
        resource_id=r.id,
        actor_user_id=user.id,
        institution_id=institution_id,
    )
    db.commit()
    return _serialize_result(r)


@router.post("/publish")
def publish_results(
    institution_id: str,
    payload: BatchIdsPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=PUBLISH_ROLES)
    inst = db.get(Institution, institution_id)
    if not inst or inst.status != "approved":
        raise HTTPException(
            status_code=403,
            detail="Only platform-approved institutions can publish official academic results.",
        )

    rows = (
        db.query(AcademicResult)
        .filter(
            AcademicResult.institution_id == institution_id,
            AcademicResult.id.in_(payload.result_ids),
            AcademicResult.status.in_(["exam_officer_approved", "registrar_approved"]),
        )
        .all()
    )
    now = datetime.now(timezone.utc)
    notified_students: set[str] = set()
    for r in rows:
        if membership and membership.role == "hod" and membership.department_id:
            course = db.get(Course, r.course_id)
            if not course or course.department_id != membership.department_id:
                continue
        r.status = "published"
        r.published_at = now
        notified_students.add(r.student_id)

    # Notify students and authorized guardians
    for sid in notified_students:
        stu = db.get(Student, sid)
        if stu and stu.user_id:
            notify_user(
                db,
                user_id=stu.user_id,
                title="New Academic Results Published",
                message=f"{inst.name} has published new official academic results to your EDUVAULT profile.",
                category="result_published",
            )
        links = (
            db.query(GuardianLink)
            .filter(GuardianLink.student_id == sid, GuardianLink.status == "active", GuardianLink.guardian_user_id.isnot(None))
            .all()
        )
        for gl in links:
            if gl.guardian_user_id:
                notify_user(
                    db,
                    user_id=gl.guardian_user_id,
                    title="Ward Results Published",
                    message=f"Official results for {stu.full_name if stu else 'your ward'} have been published.",
                    category="result_published",
                )

    record_audit_log(
        db,
        action="results.publish",
        resource_type="academic_result",
        actor_user_id=user.id,
        institution_id=institution_id,
        details={"published_count": len(rows)},
    )
    db.commit()
    return {"published_count": len(rows)}


@router.post("/{result_id}/corrections", status_code=status.HTTP_201_CREATED)
def request_result_correction(
    institution_id: str,
    result_id: str,
    payload: CorrectionRequestPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=STAFF_ROLES)
    r = db.query(AcademicResult).filter(AcademicResult.id == result_id, AcademicResult.institution_id == institution_id).first()
    if not r or r.status != "published":
        raise HTTPException(status_code=400, detail="Correction requests apply only to published results.")
    if payload.proposed_ca_score + payload.proposed_exam_score > 100.0:
        raise HTTPException(status_code=400, detail="Proposed total score cannot exceed 100.")

    corr = ResultCorrection(
        institution_id=institution_id,
        result_id=r.id,
        requested_by=user.id,
        previous_values_json={
            "ca_score": r.ca_score,
            "exam_score": r.exam_score,
            "total_score": r.total_score,
            "grade": r.grade,
            "grade_point": r.grade_point,
            "version": r.version,
        },
        proposed_values_json={
            "ca_score": payload.proposed_ca_score,
            "exam_score": payload.proposed_exam_score,
            "total_score": round(payload.proposed_ca_score + payload.proposed_exam_score, 2),
        },
        justification=payload.justification,
        status="pending",
    )
    db.add(corr)
    record_audit_log(
        db,
        action="results.correction_requested",
        resource_type="result_correction",
        resource_id=r.id,
        actor_user_id=user.id,
        institution_id=institution_id,
        details={"justification": payload.justification},
    )
    db.commit()
    return {"id": corr.id, "result_id": r.id, "status": corr.status}


@router.post("/corrections/{correction_id}/decide")
def decide_result_correction(
    institution_id: str,
    correction_id: str,
    payload: CorrectionDecisionPayload,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=PUBLISH_ROLES)
    corr = (
        db.query(ResultCorrection)
        .filter(ResultCorrection.id == correction_id, ResultCorrection.institution_id == institution_id)
        .first()
    )
    if not corr or corr.status != "pending":
        raise HTTPException(status_code=404, detail="Pending correction request not found.")

    corr.reviewed_by = user.id
    corr.reviewed_at = datetime.now(timezone.utc)

    if payload.decision == "approve":
        corr.status = "approved"
        r = db.get(AcademicResult, corr.result_id)
        if r:
            rules = _get_default_rules(db, institution_id)
            new_ca = float(corr.proposed_values_json["ca_score"])
            new_exam = float(corr.proposed_values_json["exam_score"])
            new_total = round(new_ca + new_exam, 2)
            grade, gp, remark = evaluate_score(new_total, rules, r.special_status)
            r.ca_score = new_ca
            r.exam_score = new_exam
            r.total_score = new_total
            r.grade = grade
            r.grade_point = gp
            r.remark = remark
            r.version += 1
    else:
        corr.status = "rejected"

    record_audit_log(
        db,
        action=f"results.correction_{payload.decision}",
        resource_type="result_correction",
        resource_id=corr.id,
        actor_user_id=user.id,
        institution_id=institution_id,
        details={"previous": corr.previous_values_json, "proposed": corr.proposed_values_json},
    )
    db.commit()
    return {"id": corr.id, "status": corr.status}


@router.get("/corrections")
def list_result_corrections(
    institution_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    membership = assert_institution_access(db, user, institution_id, allowed_roles=STAFF_ROLES)
    q = db.query(ResultCorrection).filter(ResultCorrection.institution_id == institution_id)
    if membership and membership.role == "lecturer":
        q = q.filter(ResultCorrection.requested_by == user.id)
    items = q.order_by(ResultCorrection.created_at.desc()).all()
    out = []
    for c in items:
        res = db.get(AcademicResult, c.result_id)
        stu = db.get(Student, res.student_id) if res else None
        crs = db.get(Course, res.course_id) if res else None
        out.append(
            {
                "id": c.id,
                "result_id": c.result_id,
                "student_name": stu.full_name if stu else None,
                "student_number": stu.student_number if stu else None,
                "course_code": crs.code if crs else None,
                "course_title": crs.title if crs else None,
                "requested_by": c.requested_by,
                "previous": c.previous_values_json,
                "proposed": c.proposed_values_json,
                "justification": c.justification,
                "status": c.status,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
        )
    return out


@router.get("/import/template", response_class=PlainTextResponse)
def download_scores_import_template(institution_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assert_institution_access(db, user, institution_id, allowed_roles=STAFF_ROLES)
    csv_text = "student_number,ca_score,exam_score,special_status\nSTU/2026/001,28,64,\n"
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="eduvault_scores_template.csv"'},
    )


@router.get("/anomalies")
def detect_result_anomalies(
    institution_id: str,
    session_id: str | None = None,
    period_id: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Detect missing scores against CourseRegistration, extreme score anomalies, and unverified historical records."""
    membership = assert_institution_access(db, user, institution_id, allowed_roles=REVIEW_ROLES)
    _assert_hod_review_allowed(db, institution_id, membership.role if membership else None)
    reg_q = db.query(CourseRegistration).filter(
        CourseRegistration.institution_id == institution_id, CourseRegistration.status == "registered"
    )
    res_q = db.query(AcademicResult).filter(AcademicResult.institution_id == institution_id)
    if session_id:
        reg_q = reg_q.filter(CourseRegistration.session_id == session_id)
        res_q = res_q.filter(AcademicResult.session_id == session_id)
    if period_id:
        reg_q = reg_q.filter(CourseRegistration.period_id == period_id)
        res_q = res_q.filter(AcademicResult.period_id == period_id)

    results = res_q.all()
    scored_keys = {(r.student_id, r.course_id, r.session_id, r.period_id) for r in results}
    missing = [
        {"student_id": reg.student_id, "course_id": reg.course_id, "period_id": reg.period_id}
        for reg in reg_q.all()
        if (reg.student_id, reg.course_id, reg.session_id, reg.period_id) not in scored_keys
    ]
    suspicious = [
        {"result_id": r.id, "student_id": r.student_id, "course_id": r.course_id, "total_score": r.total_score, "reason": "Extreme boundary score (0 or 100)"}
        for r in results
        if r.total_score in (0.0, 100.0) and not r.special_status
    ]
    unverified_historical = [
        {"result_id": r.id, "student_id": r.student_id, "course_id": r.course_id}
        for r in results
        if r.is_imported_historical and not r.is_historical_verified
    ]
    return {
        "missing_scores_count": len(missing),
        "missing_scores": missing,
        "suspicious_entries_count": len(suspicious),
        "suspicious_entries": suspicious,
        "unverified_historical_count": len(unverified_historical),
        "unverified_historical": unverified_historical,
    }


@router.post("/{result_id}/verify-historical")
def verify_historical_result(
    institution_id: str,
    result_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=PUBLISH_ROLES)
    r = db.query(AcademicResult).filter(AcademicResult.id == result_id, AcademicResult.institution_id == institution_id).first()
    if not r or not r.is_imported_historical:
        raise HTTPException(status_code=404, detail="Historical result record not found.")
    r.is_historical_verified = True
    record_audit_log(
        db,
        action="results.historical_verified",
        resource_type="academic_result",
        resource_id=r.id,
        actor_user_id=user.id,
        institution_id=institution_id,
    )
    db.commit()
    return {"id": r.id, "is_historical_verified": True}


@router.get("/class-standings")
def compute_class_standings(
    institution_id: str,
    session_id: str,
    period_id: str,
    level: str | None = None,
    department_id: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Optional secondary-school style term averages and ranked class positions."""
    assert_institution_access(db, user, institution_id, allowed_roles=STAFF_ROLES)
    q = (
        db.query(AcademicResult, Student)
        .join(Student, Student.id == AcademicResult.student_id)
        .filter(
            AcademicResult.institution_id == institution_id,
            AcademicResult.session_id == session_id,
            AcademicResult.period_id == period_id,
            AcademicResult.status == "published",
        )
    )
    if level:
        q = q.filter(Student.current_level == level)
    if department_id:
        q = q.filter(Student.department_id == department_id)

    by_student: dict[str, dict] = {}
    for res, stu in q.all():
        bucket = by_student.setdefault(
            stu.id,
            {"student_id": stu.id, "student_number": stu.student_number, "full_name": stu.full_name, "scores": []},
        )
        bucket["scores"].append(res.total_score)

    ranked = []
    for item in by_student.values():
        scores = item.pop("scores")
        avg = round(sum(scores) / len(scores), 2) if scores else 0.0
        ranked.append({**item, "subjects_taken": len(scores), "total_marks": round(sum(scores), 2), "average_score": avg})

    ranked.sort(key=lambda x: x["average_score"], reverse=True)
    for idx, entry in enumerate(ranked, start=1):
        entry["position"] = idx
    return ranked
