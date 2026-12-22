from datetime import date
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import assert_institution_access, get_current_user
from app.api.v1.institutions import resolve_delegation_policy, resolve_institution_structure
from app.models.academic import AcademicResult, Student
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
from app.models.user import User
from app.services.grading import calculate_gpa, classify_standing

router = APIRouter(prefix="/institutions/{institution_id}/academic", tags=["Academic Structure"])

STAFF_VIEW_ROLES = {"institution_admin", "hod", "lecturer", "exam_officer", "registrar", "student"}
ADMIN_MANAGE_ROLES = {"institution_admin", "hod", "exam_officer", "registrar"}


def _assert_course_allocation_allowed(db: Session, institution_id: str, membership_role: str | None) -> None:
    """Enforce the institution's configurable delegation policy for course-to-lecturer allocation."""
    if membership_role is None:
        return
    inst = db.get(Institution, institution_id)
    if not inst:
        return
    policy = resolve_delegation_policy(inst)
    allowed = policy.get("course_allocation_roles") or []
    if membership_role not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Your role ({membership_role.replace('_', ' ')}) is not permitted to allocate courses under this institution's delegation policy.",
        )


class FacultyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    code: str = Field(min_length=1, max_length=30)
    description: str | None = None


class FacultyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    code: str | None = Field(default=None, min_length=1, max_length=30)
    description: str | None = None


class DepartmentCreate(BaseModel):
    faculty_id: str | None = None
    name: str = Field(min_length=2, max_length=200)
    code: str = Field(min_length=1, max_length=30)
    description: str | None = None


class DepartmentUpdate(BaseModel):
    faculty_id: str | None = None
    name: str | None = Field(default=None, min_length=2, max_length=200)
    code: str | None = Field(default=None, min_length=1, max_length=30)
    description: str | None = None


class ProgrammeCreate(BaseModel):
    department_id: str | None = None
    name: str = Field(min_length=2, max_length=200)
    code: str = Field(min_length=1, max_length=30)
    degree_type: str = "B.Sc."
    duration_years: int = Field(default=4, ge=1, le=10)
    min_credits_graduation: int = Field(default=120, ge=1)


class ProgrammeUpdate(BaseModel):
    department_id: str | None = None
    name: str | None = Field(default=None, min_length=2, max_length=200)
    code: str | None = Field(default=None, min_length=1, max_length=30)
    degree_type: str | None = None
    duration_years: int | None = Field(default=None, ge=1, le=10)
    min_credits_graduation: int | None = Field(default=None, ge=1)


class CourseCreate(BaseModel):
    department_id: str | None = None
    programme_id: str | None = None
    code: str = Field(min_length=2, max_length=30)
    title: str = Field(min_length=2, max_length=255)
    credit_units: float = Field(default=3.0, ge=0.0, le=30.0)
    level: str = "100"
    lecturer_user_id: str | None = None
    is_elective: bool = False


class PeriodInput(BaseModel):
    name: str
    period_type: str = "semester"
    order_index: int = 1
    is_current: bool = False


class SessionCreate(BaseModel):
    name: str = Field(min_length=4, max_length=80)
    start_date: date | None = None
    end_date: date | None = None
    is_current: bool = False
    periods: list[PeriodInput] | None = None


class SessionUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=4, max_length=80)
    is_current: bool | None = None


class GradingSchemeCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    scale_type: str = "gpa_4"
    max_point: float = 4.0
    pass_mark: float = 50.0
    rules_json: dict[str, Any]
    is_default: bool = True


@router.get("/faculties")
def list_faculties(institution_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assert_institution_access(db, user, institution_id, allowed_roles=STAFF_VIEW_ROLES)
    items = db.query(Faculty).filter(Faculty.institution_id == institution_id).order_by(Faculty.name).all()
    return [{"id": f.id, "name": f.name, "code": f.code, "description": f.description} for f in items]


@router.post("/faculties", status_code=status.HTTP_201_CREATED)
def create_faculty(
    institution_id: str,
    payload: FacultyCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=ADMIN_MANAGE_ROLES)
    f = Faculty(institution_id=institution_id, name=payload.name.strip(), code=payload.code.upper().strip(), description=payload.description)
    db.add(f)
    db.commit()
    return {"id": f.id, "name": f.name, "code": f.code, "description": f.description}


@router.get("/departments")
def list_departments(institution_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assert_institution_access(db, user, institution_id, allowed_roles=STAFF_VIEW_ROLES)
    items = db.query(Department).filter(Department.institution_id == institution_id).order_by(Department.name).all()
    return [{"id": d.id, "faculty_id": d.faculty_id, "name": d.name, "code": d.code, "description": d.description} for d in items]


@router.post("/departments", status_code=status.HTTP_201_CREATED)
def create_department(
    institution_id: str,
    payload: DepartmentCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=ADMIN_MANAGE_ROLES)
    d = Department(
        institution_id=institution_id,
        faculty_id=payload.faculty_id,
        name=payload.name.strip(),
        code=payload.code.upper().strip(),
        description=payload.description,
    )
    db.add(d)
    db.commit()
    return {"id": d.id, "faculty_id": d.faculty_id, "name": d.name, "code": d.code}


@router.get("/programmes")
def list_programmes(institution_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assert_institution_access(db, user, institution_id, allowed_roles=STAFF_VIEW_ROLES)
    items = db.query(Programme).filter(Programme.institution_id == institution_id).order_by(Programme.name).all()
    return [
        {
            "id": p.id,
            "department_id": p.department_id,
            "name": p.name,
            "code": p.code,
            "degree_type": p.degree_type,
            "duration_years": p.duration_years,
            "min_credits_graduation": p.min_credits_graduation,
        }
        for p in items
    ]


@router.post("/programmes", status_code=status.HTTP_201_CREATED)
def create_programme(
    institution_id: str,
    payload: ProgrammeCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=ADMIN_MANAGE_ROLES)
    p = Programme(
        institution_id=institution_id,
        department_id=payload.department_id,
        name=payload.name.strip(),
        code=payload.code.upper().strip(),
        degree_type=payload.degree_type,
        duration_years=payload.duration_years,
        min_credits_graduation=payload.min_credits_graduation,
    )
    db.add(p)
    db.commit()
    return {"id": p.id, "name": p.name, "code": p.code, "degree_type": p.degree_type}


@router.get("/courses")
def list_courses(institution_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    membership = assert_institution_access(db, user, institution_id, allowed_roles=STAFF_VIEW_ROLES)
    q = db.query(Course).filter(Course.institution_id == institution_id)
    if membership and membership.role == "lecturer":
        q = q.filter(Course.lecturer_user_id == user.id)
    elif membership and membership.role == "hod" and membership.department_id:
        q = q.filter(Course.department_id == membership.department_id)
    items = q.order_by(Course.code).all()
    lec_ids = {c.lecturer_user_id for c in items if c.lecturer_user_id}
    lec_map = (
        {u.id: u.full_name for u in db.query(User).filter(User.id.in_(lec_ids)).all()}
        if lec_ids
        else {}
    )
    return [
        {
            "id": c.id,
            "department_id": c.department_id,
            "programme_id": c.programme_id,
            "code": c.code,
            "title": c.title,
            "credit_units": c.credit_units,
            "level": c.level,
            "lecturer_user_id": c.lecturer_user_id,
            "lecturer_name": lec_map.get(c.lecturer_user_id) if c.lecturer_user_id else None,
            "is_elective": c.is_elective,
        }
        for c in items
    ]


@router.post("/courses", status_code=status.HTTP_201_CREATED)
def create_course(
    institution_id: str,
    payload: CourseCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    membership = assert_institution_access(db, user, institution_id, allowed_roles=ADMIN_MANAGE_ROLES)
    if membership and membership.role == "hod" and membership.department_id and payload.department_id != membership.department_id:
        raise HTTPException(status_code=403, detail="HOD can only manage courses within their assigned department.")
    if payload.lecturer_user_id:
        _assert_course_allocation_allowed(db, institution_id, membership.role if membership else None)
    c = Course(
        institution_id=institution_id,
        department_id=payload.department_id,
        programme_id=payload.programme_id,
        code=payload.code.upper().strip(),
        title=payload.title.strip(),
        credit_units=payload.credit_units,
        level=payload.level,
        lecturer_user_id=payload.lecturer_user_id,
        is_elective=payload.is_elective,
    )
    db.add(c)
    db.commit()
    return {"id": c.id, "code": c.code, "title": c.title, "credit_units": c.credit_units, "level": c.level}


@router.get("/sessions")
def list_sessions(institution_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assert_institution_access(db, user, institution_id, allowed_roles=STAFF_VIEW_ROLES)
    sessions = (
        db.query(AcademicSession)
        .filter(AcademicSession.institution_id == institution_id)
        .order_by(AcademicSession.created_at.desc())
        .all()
    )
    out = []
    for s in sessions:
        periods = (
            db.query(AcademicPeriod)
            .filter(AcademicPeriod.session_id == s.id)
            .order_by(AcademicPeriod.order_index)
            .all()
        )
        out.append(
            {
                "id": s.id,
                "name": s.name,
                "start_date": s.start_date.isoformat() if s.start_date else None,
                "end_date": s.end_date.isoformat() if s.end_date else None,
                "is_current": s.is_current,
                "periods": [
                    {
                        "id": p.id,
                        "name": p.name,
                        "period_type": p.period_type,
                        "order_index": p.order_index,
                        "is_current": p.is_current,
                    }
                    for p in periods
                ],
            }
        )
    return out


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def create_session(
    institution_id: str,
    payload: SessionCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=ADMIN_MANAGE_ROLES)
    if payload.is_current:
        db.query(AcademicSession).filter(AcademicSession.institution_id == institution_id).update({"is_current": False})
    s = AcademicSession(
        institution_id=institution_id,
        name=payload.name.strip(),
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_current=payload.is_current,
    )
    db.add(s)
    db.flush()
    periods_to_create = payload.periods
    if not periods_to_create:
        inst = db.get(Institution, institution_id)
        struct = resolve_institution_structure(inst) if inst else {}
        p_type = struct.get("period_type", "semester")
        def_names = struct.get("default_periods") or ["First Semester", "Second Semester"]
        periods_to_create = [
            PeriodInput(name=p_name, period_type=p_type, order_index=idx, is_current=(idx == 1))
            for idx, p_name in enumerate(def_names, start=1)
        ]
    created_periods = []
    for p in periods_to_create:
        period = AcademicPeriod(
            institution_id=institution_id,
            session_id=s.id,
            name=p.name.strip(),
            period_type=p.period_type,
            order_index=p.order_index,
            is_current=p.is_current,
        )
        db.add(period)
        db.flush()
        created_periods.append({"id": period.id, "name": period.name, "period_type": period.period_type})
    db.commit()
    return {"id": s.id, "name": s.name, "is_current": s.is_current, "periods": created_periods}


@router.get("/grading-schemes")
def list_grading_schemes(institution_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assert_institution_access(db, user, institution_id, allowed_roles=STAFF_VIEW_ROLES)
    schemes = db.query(GradingScheme).filter(GradingScheme.institution_id == institution_id).all()
    return [
        {
            "id": g.id,
            "name": g.name,
            "scale_type": g.scale_type,
            "max_point": g.max_point,
            "pass_mark": g.pass_mark,
            "rules_json": g.rules_json,
            "is_default": g.is_default,
        }
        for g in schemes
    ]


@router.post("/grading-schemes", status_code=status.HTTP_201_CREATED)
def create_grading_scheme(
    institution_id: str,
    payload: GradingSchemeCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=ADMIN_MANAGE_ROLES)
    if payload.is_default:
        db.query(GradingScheme).filter(GradingScheme.institution_id == institution_id).update({"is_default": False})
    g = GradingScheme(
        institution_id=institution_id,
        name=payload.name.strip(),
        scale_type=payload.scale_type,
        max_point=payload.max_point,
        pass_mark=payload.pass_mark,
        rules_json=payload.rules_json,
        is_default=payload.is_default,
    )
    db.add(g)
    db.commit()
    return {"id": g.id, "name": g.name, "scale_type": g.scale_type, "max_point": g.max_point, "is_default": g.is_default}


class CourseUpdate(BaseModel):
    department_id: str | None = None
    code: str | None = Field(default=None, min_length=2, max_length=30)
    title: str | None = None
    credit_units: float | None = Field(default=None, ge=0.0, le=30.0)
    level: str | None = None
    lecturer_user_id: str | None = None
    is_elective: bool | None = None


@router.patch("/courses/{course_id}")
def update_course(
    institution_id: str,
    course_id: str,
    payload: CourseUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    membership = assert_institution_access(db, user, institution_id, allowed_roles=ADMIN_MANAGE_ROLES)
    c = db.query(Course).filter(Course.id == course_id, Course.institution_id == institution_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Course not found.")
    if membership and membership.role == "hod" and membership.department_id and c.department_id != membership.department_id:
        raise HTTPException(status_code=403, detail="HOD can only manage courses within their assigned department.")
    updates = payload.model_dump(exclude_unset=True)
    if "lecturer_user_id" in updates and updates["lecturer_user_id"] != c.lecturer_user_id:
        _assert_course_allocation_allowed(db, institution_id, membership.role if membership else None)
    if "code" in updates and updates["code"] is not None:
        updates["code"] = updates["code"].upper().strip()
    if "title" in updates and updates["title"] is not None:
        updates["title"] = updates["title"].strip()
    for k, v in updates.items():
        setattr(c, k, v)
    db.commit()
    return {
        "id": c.id,
        "department_id": c.department_id,
        "code": c.code,
        "title": c.title,
        "credit_units": c.credit_units,
        "level": c.level,
        "lecturer_user_id": c.lecturer_user_id,
    }


@router.delete("/courses/{course_id}")
def delete_course(institution_id: str, course_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    membership = assert_institution_access(db, user, institution_id, allowed_roles=ADMIN_MANAGE_ROLES)
    c = db.query(Course).filter(Course.id == course_id, Course.institution_id == institution_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Course not found.")
    if membership and membership.role == "hod" and membership.department_id and c.department_id != membership.department_id:
        raise HTTPException(status_code=403, detail="HOD can only delete courses within their assigned department.")
    db.delete(c)
    db.commit()
    return {"deleted": course_id}


@router.patch("/faculties/{faculty_id}")
def update_faculty(
    institution_id: str,
    faculty_id: str,
    payload: FacultyUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=ADMIN_MANAGE_ROLES)
    f = db.query(Faculty).filter(Faculty.id == faculty_id, Faculty.institution_id == institution_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="Faculty not found.")
    if payload.name is not None:
        f.name = payload.name.strip()
    if payload.code is not None:
        f.code = payload.code.upper().strip()
    if payload.description is not None:
        f.description = payload.description
    db.commit()
    return {"id": f.id, "name": f.name, "code": f.code, "description": f.description}


@router.delete("/faculties/{faculty_id}")
def delete_faculty(institution_id: str, faculty_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assert_institution_access(db, user, institution_id, allowed_roles=ADMIN_MANAGE_ROLES)
    f = db.query(Faculty).filter(Faculty.id == faculty_id, Faculty.institution_id == institution_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="Faculty not found.")
    db.delete(f)
    db.commit()
    return {"deleted": faculty_id}


@router.patch("/departments/{dept_id}")
def update_department(
    institution_id: str,
    dept_id: str,
    payload: DepartmentUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=ADMIN_MANAGE_ROLES)
    d = db.query(Department).filter(Department.id == dept_id, Department.institution_id == institution_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Department not found.")
    if payload.faculty_id is not None:
        d.faculty_id = payload.faculty_id or None
    if payload.name is not None:
        d.name = payload.name.strip()
    if payload.code is not None:
        d.code = payload.code.upper().strip()
    if payload.description is not None:
        d.description = payload.description
    db.commit()
    return {"id": d.id, "faculty_id": d.faculty_id, "name": d.name, "code": d.code, "description": d.description}


@router.delete("/departments/{dept_id}")
def delete_department(institution_id: str, dept_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assert_institution_access(db, user, institution_id, allowed_roles=ADMIN_MANAGE_ROLES)
    d = db.query(Department).filter(Department.id == dept_id, Department.institution_id == institution_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Department not found.")
    db.delete(d)
    db.commit()
    return {"deleted": dept_id}


@router.patch("/programmes/{prog_id}")
def update_programme(
    institution_id: str,
    prog_id: str,
    payload: ProgrammeUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=ADMIN_MANAGE_ROLES)
    p = db.query(Programme).filter(Programme.id == prog_id, Programme.institution_id == institution_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Programme not found.")
    if payload.department_id is not None:
        p.department_id = payload.department_id or None
    if payload.name is not None:
        p.name = payload.name.strip()
    if payload.code is not None:
        p.code = payload.code.upper().strip()
    if payload.degree_type is not None:
        p.degree_type = payload.degree_type.strip()
    if payload.duration_years is not None:
        p.duration_years = payload.duration_years
    if payload.min_credits_graduation is not None:
        p.min_credits_graduation = payload.min_credits_graduation
    db.commit()
    return {
        "id": p.id,
        "department_id": p.department_id,
        "name": p.name,
        "code": p.code,
        "degree_type": p.degree_type,
        "duration_years": p.duration_years,
    }


@router.delete("/programmes/{prog_id}")
def delete_programme(institution_id: str, prog_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assert_institution_access(db, user, institution_id, allowed_roles=ADMIN_MANAGE_ROLES)
    p = db.query(Programme).filter(Programme.id == prog_id, Programme.institution_id == institution_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Programme not found.")
    db.delete(p)
    db.commit()
    return {"deleted": prog_id}


@router.patch("/sessions/{session_id}")
def update_session(
    institution_id: str,
    session_id: str,
    payload: SessionUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_institution_access(db, user, institution_id, allowed_roles=ADMIN_MANAGE_ROLES)
    s = db.query(AcademicSession).filter(AcademicSession.id == session_id, AcademicSession.institution_id == institution_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Academic session not found.")
    if payload.name is not None:
        s.name = payload.name.strip()
    if payload.is_current is not None:
        if payload.is_current:
            db.query(AcademicSession).filter(AcademicSession.institution_id == institution_id).update({"is_current": False})
        s.is_current = payload.is_current
    db.commit()
    return {"id": s.id, "name": s.name, "is_current": s.is_current}


@router.delete("/sessions/{session_id}")
def delete_session(institution_id: str, session_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    assert_institution_access(db, user, institution_id, allowed_roles=ADMIN_MANAGE_ROLES)
    s = db.query(AcademicSession).filter(AcademicSession.id == session_id, AcademicSession.institution_id == institution_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Academic session not found.")
    db.delete(s)
    db.commit()
    return {"deleted": session_id}


@router.get("/hierarchy")
def get_institution_hierarchy(
    institution_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return the institution's complete administrative structure tree with department/programme/level/student rollups."""
    membership = assert_institution_access(db, user, institution_id, allowed_roles=STAFF_VIEW_ROLES)
    inst = db.get(Institution, institution_id)
    if not inst:
        raise HTTPException(status_code=404, detail="Institution not found.")

    struct = resolve_institution_structure(inst)
    faculties = db.query(Faculty).filter(Faculty.institution_id == institution_id).order_by(Faculty.name).all()
    departments = db.query(Department).filter(Department.institution_id == institution_id).order_by(Department.name).all()
    programmes = db.query(Programme).filter(Programme.institution_id == institution_id).order_by(Programme.name).all()

    course_q = db.query(Course).filter(Course.institution_id == institution_id)
    if membership and membership.role == "lecturer":
        course_q = course_q.filter(Course.lecturer_user_id == user.id)
    courses = course_q.order_by(Course.code).all()

    students = db.query(Student).filter(Student.institution_id == institution_id).order_by(Student.full_name).all()

    res_q = db.query(AcademicResult).filter(AcademicResult.institution_id == institution_id)
    if membership and membership.role == "lecturer":
        lecturer_course_ids = {c.id for c in courses}
        res_q = res_q.filter(AcademicResult.course_id.in_(lecturer_course_ids)) if lecturer_course_ids else res_q.filter(False)
    all_results = res_q.all()

    scheme = (
        db.query(GradingScheme)
        .filter(GradingScheme.institution_id == institution_id, GradingScheme.is_default.is_(True))
        .first()
    )
    rules = scheme.rules_json if scheme else None
    repeat_policy = (rules or {}).get("repeat_policy", "highest")

    fac_map = {f.id: f for f in faculties}
    dept_map = {d.id: d for d in departments}
    prog_map = {p.id: p for p in programmes}

    results_by_student: dict[str, list[AcademicResult]] = {}
    for r in all_results:
        results_by_student.setdefault(r.student_id, []).append(r)

    def summarize_student(s: Student) -> dict[str, Any]:
        s_results = results_by_student.get(s.id, [])
        pub_rows = [r for r in s_results if r.status == "published"]
        pending_rows = [r for r in s_results if r.status != "published"]
        calc_rows = [
            {
                "course_id": r.course_id,
                "credit_units": r.credit_units,
                "grade_point": r.grade_point,
                "special_status": r.special_status,
            }
            for r in pub_rows
        ]
        gpa_info = calculate_gpa(calc_rows, repeat_policy=repeat_policy) if calc_rows else {"gpa": 0.0, "total_credit_units": 0.0}
        avg_score = round(sum(r.total_score for r in pub_rows) / len(pub_rows), 2) if pub_rows else 0.0
        fac_obj = fac_map.get(s.faculty_id) if s.faculty_id else None
        dept_obj = dept_map.get(s.department_id) if s.department_id else None
        if not fac_obj and dept_obj and dept_obj.faculty_id:
            fac_obj = fac_map.get(dept_obj.faculty_id)
        prog_obj = prog_map.get(s.programme_id) if s.programme_id else None
        return {
            "id": s.id,
            "student_number": s.student_number,
            "full_name": s.full_name,
            "email": s.email,
            "current_level": s.current_level,
            "admission_year": s.admission_year,
            "status": s.status,
            "faculty_id": fac_obj.id if fac_obj else s.faculty_id,
            "faculty_name": fac_obj.name if fac_obj else None,
            "faculty_code": fac_obj.code if fac_obj else None,
            "department_id": s.department_id,
            "department_name": dept_obj.name if dept_obj else None,
            "department_code": dept_obj.code if dept_obj else None,
            "programme_id": s.programme_id,
            "programme_name": prog_obj.name if prog_obj else None,
            "programme_code": prog_obj.code if prog_obj else None,
            "published_results_count": len(pub_rows),
            "pending_results_count": len(pending_rows),
            "cgpa": gpa_info["gpa"],
            "total_credit_units": gpa_info["total_credit_units"],
            "average_score": avg_score,
            "standing": classify_standing(gpa_info["gpa"], rules) if pub_rows else "No Published Results",
        }

    serialized_students = [summarize_student(s) for s in students]

    def build_department_node(d: Department) -> dict[str, Any]:
        d_progs = [p for p in programmes if p.department_id == d.id]
        d_courses = [c for c in courses if c.department_id == d.id]
        d_students = [st for st in serialized_students if st["department_id"] == d.id]
        pub_cnt = sum(st["published_results_count"] for st in d_students)
        pend_cnt = sum(st["pending_results_count"] for st in d_students)
        levels = sorted({st["current_level"] for st in d_students if st["current_level"]})
        prog_nodes = []
        for p in d_progs:
            p_students = [st for st in d_students if st["programme_id"] == p.id]
            p_courses = [c for c in courses if c.programme_id == p.id or (c.programme_id is None and c.department_id == d.id)]
            prog_nodes.append(
                {
                    "id": p.id,
                    "department_id": d.id,
                    "name": p.name,
                    "code": p.code,
                    "degree_type": p.degree_type,
                    "duration_years": p.duration_years,
                    "min_credits_graduation": p.min_credits_graduation,
                    "students_count": len(p_students),
                    "courses_count": len(p_courses),
                    "levels": sorted({st["current_level"] for st in p_students if st["current_level"]}),
                }
            )
        return {
            "id": d.id,
            "faculty_id": d.faculty_id,
            "name": d.name,
            "code": d.code,
            "description": d.description,
            "stats": {
                "programmes_count": len(d_progs),
                "courses_count": len(d_courses),
                "students_count": len(d_students),
                "published_results_count": pub_cnt,
                "pending_results_count": pend_cnt,
            },
            "levels": levels,
            "programmes": prog_nodes,
            "students": d_students,
        }

    dept_nodes_by_fac: dict[str | None, list[dict[str, Any]]] = {}
    for d in departments:
        dept_nodes_by_fac.setdefault(d.faculty_id, []).append(build_department_node(d))

    faculty_nodes = []
    for f in faculties:
        f_depts = dept_nodes_by_fac.get(f.id, [])
        direct_students = [st for st in serialized_students if st["faculty_id"] == f.id and not st["department_id"]]
        total_students = sum(dn["stats"]["students_count"] for dn in f_depts) + len(direct_students)
        total_progs = sum(dn["stats"]["programmes_count"] for dn in f_depts)
        total_courses = sum(dn["stats"]["courses_count"] for dn in f_depts)
        total_pub = sum(dn["stats"]["published_results_count"] for dn in f_depts) + sum(
            st["published_results_count"] for st in direct_students
        )
        total_pend = sum(dn["stats"]["pending_results_count"] for dn in f_depts) + sum(
            st["pending_results_count"] for st in direct_students
        )
        faculty_nodes.append(
            {
                "id": f.id,
                "name": f.name,
                "code": f.code,
                "description": f.description,
                "stats": {
                    "departments_count": len(f_depts),
                    "programmes_count": total_progs,
                    "courses_count": total_courses,
                    "students_count": total_students,
                    "published_results_count": total_pub,
                    "pending_results_count": total_pend,
                },
                "departments": f_depts,
                "direct_students": direct_students,
            }
        )

    unassigned_departments = dept_nodes_by_fac.get(None, [])
    # Any department pointing to a deleted/non-existent faculty_id also falls under unassigned_departments
    for fid, dlist in dept_nodes_by_fac.items():
        if fid is not None and fid not in fac_map:
            unassigned_departments.extend(dlist)

    unassigned_students = [
        st for st in serialized_students if not st["faculty_id"] and not st["department_id"]
    ]

    return {
        "institution_id": institution_id,
        "institution_name": inst.name,
        "category": inst.category,
        "structure_config": struct,
        "summary": {
            "faculties_count": len(faculties),
            "departments_count": len(departments),
            "programmes_count": len(programmes),
            "courses_count": len(courses),
            "students_count": len(serialized_students),
            "unassigned_students_count": len(unassigned_students),
        },
        "faculties": faculty_nodes,
        "unassigned_departments": unassigned_departments,
        "unassigned_students": unassigned_students,
    }
