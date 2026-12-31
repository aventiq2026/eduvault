from datetime import datetime
from typing import Any
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base
from app.models.base import TimestampMixin, UUIDPrimaryKeyMixin


class SubscriptionPlan(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "subscription_plans"

    code: Mapped[str] = mapped_column(String(60), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    # institution, student, employer
    target_type: Mapped[str] = mapped_column(String(30), index=True, nullable=False)
    # Optional tier for institution plans: "secondary" | "higher_ed" | None (all)
    institution_tier: Mapped[str | None] = mapped_column(String(30), index=True, nullable=True)
    # monthly, yearly, pay_as_you_go
    billing_interval: Mapped[str] = mapped_column(String(30), default="monthly", nullable=False)
    price_amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    student_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    verification_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    features_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Subscription(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "subscriptions"

    plan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("subscription_plans.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    institution_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("institutions.id", ondelete="CASCADE"), index=True, nullable=True
    )
    organization_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=True
    )
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=True
    )
    # active, past_due, cancelled, trialing
    status: Mapped[str] = mapped_column(String(30), default="active", index=True, nullable=False)
    current_period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    current_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    provider: Mapped[str] = mapped_column(String(30), default="stripe", nullable=False)
    provider_sub_id: Mapped[str | None] = mapped_column(String(120), nullable=True)


class Payment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "payments"

    subscription_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("subscriptions.id", ondelete="SET NULL"), nullable=True
    )
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    institution_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    organization_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    # stripe, paystack, flutterwave
    provider: Mapped[str] = mapped_column(String(30), default="stripe", nullable=False)
    provider_reference: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    # pending, succeeded, failed, refunded
    status: Mapped[str] = mapped_column(String(30), default="pending", index=True, nullable=False)
    purpose: Mapped[str] = mapped_column(String(120), default="subscription", nullable=False)
    invoice_number: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
