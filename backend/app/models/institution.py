from datetime import date, datetime
from typing import Any
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class Institution(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "institutions"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    country: Mapped[str] = mapped_column(String(100), nullable=False)
    state_region: Mapped[str] = mapped_column(String(100), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    website: Mapped[str | None] = mapped_column(String(255), nullable=True)
    official_email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str] = mapped_column(String(50), nullable=False)
    accreditation_number: Mapped[str | None] = mapped_column(String(120), nullable=True)
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    primary_color: Mapped[str] = mapped_column(String(20), default="#0F172A", nullable=False)
    accent_color: Mapped[str] = mapped_column(String(20), default="#2563EB", nullable=False)
    rep_name: Mapped[str] = mapped_column(String(255), nullable=False)
    rep_designation: Mapped[str] = mapped_column(String(120), nullable=False)
    accreditation_doc_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # pending, approved, rejected, suspended
    status: Mapped[str] = mapped_column(String(30), default="pending", index=True, nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_by: Mapped[str | None] = mapped_column(String(36), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    settings_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    memberships = relationship("InstitutionMembership", back_populates="institution", cascade="all, delete-orphan")
    signing_keys = relationship("InstitutionSigningKey", back_populates="institution", cascade="all, delete-orphan")


class InstitutionSigningKey(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "institution_signing_keys"

    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    key_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    algorithm: Mapped[str] = mapped_column(String(30), default="Ed25519", nullable=False)
    public_key_pem: Mapped[str] = mapped_column(Text, nullable=False)
    encrypted_private_key: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    institution = relationship("Institution", back_populates="signing_keys")


class Faculty(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "faculties"
    __table_args__ = (UniqueConstraint("institution_id", "code", name="uq_faculty_code"),)

    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class Department(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "departments"
    __table_args__ = (UniqueConstraint("institution_id", "code", name="uq_department_code"),)

    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    faculty_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("faculties.id", ondelete="SET NULL"), index=True, nullable=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class Programme(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "programmes"
    __table_args__ = (UniqueConstraint("institution_id", "code", name="uq_programme_code"),)

    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    department_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("departments.id", ondelete="SET NULL"), index=True, nullable=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    degree_type: Mapped[str] = mapped_column(String(80), default="B.Sc.", nullable=False)
    duration_years: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    min_credits_graduation: Mapped[int] = mapped_column(Integer, default=120, nullable=False)


class Course(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "courses"
    __table_args__ = (UniqueConstraint("institution_id", "code", name="uq_course_code"),)

    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    department_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("departments.id", ondelete="SET NULL"), index=True, nullable=True
    )
    programme_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("programmes.id", ondelete="SET NULL"), index=True, nullable=True
    )
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    credit_units: Mapped[float] = mapped_column(Float, default=3.0, nullable=False)
    level: Mapped[str] = mapped_column(String(40), default="100", nullable=False)
    lecturer_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    is_elective: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class AcademicSession(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "academic_sessions"
    __table_args__ = (UniqueConstraint("institution_id", "name", name="uq_session_name"),)

    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    periods = relationship("AcademicPeriod", back_populates="session", cascade="all, delete-orphan")


class AcademicPeriod(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "academic_periods"

    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("academic_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    period_type: Mapped[str] = mapped_column(String(30), default="semester", nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    session = relationship("AcademicSession", back_populates="periods")


class GradingScheme(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "grading_schemes"

    institution_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    scale_type: Mapped[str] = mapped_column(String(30), default="gpa_4", nullable=False)
    max_point: Mapped[float] = mapped_column(Float, default=4.0, nullable=False)
    pass_mark: Mapped[float] = mapped_column(Float, default=50.0, nullable=False)
    # rules_json: { "bands": [{"min": 90, "max": 100, "grade": "A", "point": 4.0, "remark": "Distinction"}],
    #               "classifications": [{"min_cgpa": 3.7, "label": "Summa Cum Laude"}],
    #               "repeat_policy": "highest" | "latest" | "average" }
    rules_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
