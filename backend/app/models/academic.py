from datetime import date, datetime
from typing import Any
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Student(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "students"
    __table_args__ = (UniqueConstraint("institution_id", "student_number", name="uq_inst_student_number"),)

    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    student_number: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(30), nullable=True)
    faculty_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("faculties.id", ondelete="SET NULL"), nullable=True)
    department_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    programme_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("programmes.id", ondelete="SET NULL"), nullable=True)
    current_level: Mapped[str] = mapped_column(String(40), default="100", nullable=False)
    admission_year: Mapped[int] = mapped_column(Integer, default=2025, nullable=False)
    graduation_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # active, graduated, transferred, withdrawn, suspended
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False)
    is_imported_historical: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class GuardianLink(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "guardian_links"

    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    guardian_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    relationship: Mapped[str] = mapped_column(String(60), default="parent", nullable=False)
    invite_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    # pending, active, revoked
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    can_view_results: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_view_attendance: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_download_reports: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    authorized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CourseRegistration(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "course_registrations"
    __table_args__ = (
        UniqueConstraint("student_id", "course_id", "session_id", "period_id", name="uq_course_reg"),
    )

    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    course_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="CASCADE"), index=True, nullable=False
    )
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("academic_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    period_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("academic_periods.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # registered, withdrawn, deferred, repeated
    status: Mapped[str] = mapped_column(String(30), default="registered", nullable=False)


class AcademicResult(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "academic_results"
    __table_args__ = (
        UniqueConstraint("student_id", "course_id", "session_id", "period_id", name="uq_student_course_period_result"),
    )

    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("students.id", ondelete="CASCADE"), index=True, nullable=False
    )
    course_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("courses.id", ondelete="CASCADE"), index=True, nullable=False
    )
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("academic_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    period_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("academic_periods.id", ondelete="CASCADE"), index=True, nullable=False
    )
    ca_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    exam_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    grade: Mapped[str] = mapped_column(String(20), default="F", nullable=False)
    grade_point: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    credit_units: Mapped[float] = mapped_column(Float, default=3.0, nullable=False)
    special_status: Mapped[str | None] = mapped_column(String(20), nullable=True)  # INC, W, DEF, RESIT
    remark: Mapped[str | None] = mapped_column(String(120), nullable=True)
    teacher_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    principal_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    attendance_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    # draft, submitted, exam_officer_approved, registrar_approved, published, rejected
    status: Mapped[str] = mapped_column(String(40), default="draft", index=True, nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    approved_by_exam_officer: Mapped[str | None] = mapped_column(String(36), nullable=True)
    approved_by_registrar: Mapped[str | None] = mapped_column(String(36), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_imported_historical: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_historical_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class ResultCorrection(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "result_corrections"

    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    result_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("academic_results.id", ondelete="CASCADE"), index=True, nullable=False
    )
    requested_by: Mapped[str] = mapped_column(String(36), nullable=False)
    previous_values_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    proposed_values_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    justification: Mapped[str] = mapped_column(Text, nullable=False)
    # pending, approved, rejected
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    reviewed_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
