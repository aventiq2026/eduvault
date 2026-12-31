import secrets
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.core.audit import notify_user, record_audit_log
from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_client_ip, get_current_user
from app.core.security import (
    create_access_token,
    create_refresh_token_raw,
    create_scoped_token,
    decode_scoped_token,
    generate_mfa_secret,
    get_mfa_provisioning_uri,
    hash_password,
    hash_token,
    verify_mfa_code,
    verify_password,
)
from app.models.academic import Student
from app.models.user import InstitutionMembership, RefreshToken, User
from app.services.email_service import is_email_configured

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _require_email_verification() -> bool:
    return is_email_configured() and (settings.APP_ENV or "").strip().lower() != "test"

SELF_REGISTER_ROLES = {"student", "parent", "employer", "verifying_org", "institution_admin"}


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=255)
    phone: str | None = None
    country: str | None = Field(default=None, max_length=100)
    role: str = Field(default="student")


class LoginRequest(BaseModel):
    email: str = Field(min_length=2, max_length=255)
    password: str
    mfa_code: str | None = None


class RefreshRequest(BaseModel):
    refresh_token: str


class UpdateProfileRequest(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    country: str | None = Field(default=None, max_length=100)
    preferred_theme: str | None = Field(default=None, pattern="^(light|dark|system)$")
    preferred_locale: str | None = None
    notification_prefs: dict | None = None


class MFAVerifyRequest(BaseModel):
    code: str = Field(min_length=6, max_length=6)


def _issue_token_pair(db: Session, user: User, request: Request | None, family_id: str | None = None) -> dict:
    access_token = create_access_token(subject=user.id, role=user.role)
    raw_refresh = create_refresh_token_raw()
    rt = RefreshToken(
        user_id=user.id,
        token_hash=hash_token(raw_refresh),
        family_id=family_id or secrets.token_hex(16),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        user_agent=(request.headers.get("user-agent")[:250] if request and request.headers.get("user-agent") else None),
        ip_address=get_client_ip(request),
    )
    db.add(rt)
    return {
        "access_token": access_token,
        "refresh_token": raw_refresh,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


def _serialize_user(db: Session, user: User) -> dict:
    memberships = (
        db.query(InstitutionMembership)
        .filter(InstitutionMembership.user_id == user.id, InstitutionMembership.is_active.is_(True))
        .all()
    )
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "phone": user.phone,
        "country": user.country,
        "role": user.role,
        "is_active": user.is_active,
        "is_verified": user.is_verified,
        "mfa_enabled": user.mfa_enabled,
        "preferred_theme": user.preferred_theme,
        "preferred_locale": user.preferred_locale,
        "notification_prefs": user.notification_prefs_json,
        "memberships": [
            {
                "id": m.id,
                "institution_id": m.institution_id,
                "role": m.role,
                "department_id": m.department_id,
                "permissions": m.permissions_json,
            }
            for m in memberships
        ],
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    role = payload.role.lower().strip()
    if role not in SELF_REGISTER_ROLES:
        raise HTTPException(status_code=400, detail=f"Self-registration is not allowed for role '{role}'.")

    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    must_verify = _require_email_verification()
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip() if payload.phone else None,
        country=payload.country.strip() if payload.country else None,
        role=role,
        is_verified=not must_verify,
    )
    db.add(user)
    db.flush()

    # Auto-link pre-registered student records with matching email
    if role == "student":
        matching_students = db.query(Student).filter(Student.email == email, Student.user_id.is_(None)).all()
        for stu in matching_students:
            stu.user_id = user.id
            exists = (
                db.query(InstitutionMembership)
                .filter(
                    InstitutionMembership.user_id == user.id,
                    InstitutionMembership.institution_id == stu.institution_id,
                )
                .first()
            )
            if not exists:
                db.add(InstitutionMembership(user_id=user.id, institution_id=stu.institution_id, role="student"))

    verify_token = create_scoped_token("email_verify", user.email, user.id, minutes=60 * 24)
    notify_user(
        db,
        user_id=user.id,
        title=f"Welcome to {settings.APP_NAME} — Verify Your Email",
        message=f"Welcome to {settings.APP_NAME}! Confirm your email address within 24 hours: {settings.FRONTEND_URL}/verify-email?token={verify_token}",
        category="security",
    )

    record_audit_log(
        db,
        action="auth.register",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        ip_address=get_client_ip(request),
        details={"role": role, "verification_required": must_verify},
    )
    if must_verify:
        db.commit()
        return {
            "user": _serialize_user(db, user),
            "verification_required": True,
            "message": "Account created! Please check your email and click the verification link before signing in.",
        }

    tokens = _issue_token_pair(db, user, request)
    db.commit()
    return {"user": _serialize_user(db, user), "verification_required": False, **tokens}


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    identifier = payload.email.strip()
    user: User | None = None
    if "@" in identifier:
        user = db.query(User).filter(User.email == identifier.lower()).first()
    else:
        # Resolve Student Matriculation / Admission Number to linked User account
        matched_students = (
            db.query(Student)
            .filter(func.lower(Student.student_number) == identifier.lower())
            .all()
        )
        candidate_user_ids: set[str] = set()
        for stu in matched_students:
            if stu.user_id:
                candidate_user_ids.add(stu.user_id)
            elif stu.email:
                u_by_email = db.query(User).filter(User.email == stu.email.lower()).first()
                if u_by_email:
                    stu.user_id = u_by_email.id
                    candidate_user_ids.add(u_by_email.id)
        if len(candidate_user_ids) > 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Multiple institutions share this student ID format. Please sign in using your email address.",
            )
        if len(candidate_user_ids) == 1:
            user = db.get(User, next(iter(candidate_user_ids)))

    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated.")
    if _require_email_verification() and not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Please verify your email address before signing in. Check your inbox for the verification link.",
        )
    if user.mfa_enabled:
        if not payload.mfa_code or not user.mfa_secret or not verify_mfa_code(user.mfa_secret, payload.mfa_code):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Valid two-factor authentication code is required.",
            )

    client_ip = get_client_ip(request)
    if user.last_login_at is not None and client_ip:
        known_ip = (
            db.query(RefreshToken.id)
            .filter(RefreshToken.user_id == user.id, RefreshToken.ip_address == client_ip)
            .first()
        )
        if not known_ip:
            notify_user(
                db,
                user_id=user.id,
                title="Security Alert: Sign-in From New IP",
                message=f"Your EDUVAULT account was accessed from IP {client_ip}. Review active sessions if unfamiliar.",
                category="security_alert",
            )

    user.last_login_at = datetime.now(timezone.utc)
    tokens = _issue_token_pair(db, user, request)
    record_audit_log(
        db,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        ip_address=client_ip,
    )
    db.commit()
    return {"user": _serialize_user(db, user), **tokens}


@router.post("/refresh")
def refresh_tokens(payload: RefreshRequest, request: Request, db: Session = Depends(get_db)):
    token_hash = hash_token(payload.refresh_token)
    rt = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
    now = datetime.now(timezone.utc)
    if not rt:
        raise HTTPException(status_code=401, detail="Invalid refresh token.")
    if rt.revoked_at is not None:
        # Reuse detected: revoke entire family
        db.query(RefreshToken).filter(RefreshToken.family_id == rt.family_id).update({"revoked_at": now})
        db.commit()
        raise HTTPException(status_code=401, detail="Refresh token reuse detected. Session revoked.")

    expires = rt.expires_at if rt.expires_at.tzinfo else rt.expires_at.replace(tzinfo=timezone.utc)
    if expires < now:
        raise HTTPException(status_code=401, detail="Refresh token expired.")

    user = db.get(User, rt.user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User inactive.")

    rt.revoked_at = now
    new_pair = _issue_token_pair(db, user, request, family_id=rt.family_id)
    db.commit()
    return {"user": _serialize_user(db, user), **new_pair}


@router.post("/logout")
def logout(payload: RefreshRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    token_hash = hash_token(payload.refresh_token)
    rt = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash, RefreshToken.user_id == current_user.id).first()
    if rt:
        rt.revoked_at = datetime.now(timezone.utc)
        db.commit()
    return {"status": "logged_out"}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _serialize_user(db, current_user)


@router.patch("/me")
def update_me(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        current_user.phone = payload.phone.strip() or None
    if payload.country is not None:
        current_user.country = payload.country.strip() or None
    if payload.preferred_theme is not None:
        current_user.preferred_theme = payload.preferred_theme
    if payload.preferred_locale is not None:
        current_user.preferred_locale = payload.preferred_locale
    if payload.notification_prefs is not None:
        current_user.notification_prefs_json = payload.notification_prefs
    db.commit()
    return _serialize_user(db, current_user)


@router.post("/mfa/setup")
def setup_mfa(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    secret = generate_mfa_secret()
    current_user.mfa_secret = secret
    db.commit()
    return {
        "secret": secret,
        "provisioning_uri": get_mfa_provisioning_uri(secret, current_user.email),
    }


@router.post("/mfa/verify")
def verify_mfa(payload: MFAVerifyRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not current_user.mfa_secret:
        raise HTTPException(status_code=400, detail="MFA setup has not been initiated.")
    if not verify_mfa_code(current_user.mfa_secret, payload.code):
        raise HTTPException(status_code=400, detail="Invalid verification code.")
    current_user.mfa_enabled = True
    record_audit_log(db, action="auth.mfa_enabled", resource_type="user", resource_id=current_user.id, actor_user_id=current_user.id)
    db.commit()
    return {"mfa_enabled": True}


class PasswordResetRequestPayload(BaseModel):
    email: EmailStr


class PasswordResetConfirmPayload(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class EmailVerifyConfirmPayload(BaseModel):
    token: str


@router.post("/password-reset/request")
def request_password_reset(payload: PasswordResetRequestPayload, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email, User.is_active.is_(True)).first()
    dev_token: str | None = None
    if user:
        token = create_scoped_token("password_reset", user.password_hash[-16:], user.id, minutes=30)
        notify_user(
            db,
            user_id=user.id,
            title="Password Reset Requested",
            message=f"Use your password reset link within 30 minutes: {settings.FRONTEND_URL}/reset-password?token={token}",
            category="security",
        )
        record_audit_log(
            db,
            action="auth.password_reset_requested",
            resource_type="user",
            resource_id=user.id,
            actor_user_id=user.id,
            ip_address=get_client_ip(request),
        )
        db.commit()
        if settings.APP_ENV.lower() != "production":
            dev_token = token
    # Always return generic 200 to prevent account enumeration
    out: dict = {"status": "If an active account matches that email, reset instructions have been sent."}
    if dev_token:
        out["dev_reset_token"] = dev_token
    return out


@router.post("/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirmPayload, request: Request, db: Session = Depends(get_db)):
    try:
        claims = decode_scoped_token(payload.token, "password_reset")
        user_id = claims.get("sub")
        pw_fingerprint = claims.get("rid")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token.")

    user = db.get(User, user_id)
    if not user or not user.is_active or user.password_hash[-16:] != pw_fingerprint:
        raise HTTPException(status_code=400, detail="Reset token has already been used or is invalid.")

    now = datetime.now(timezone.utc)
    user.password_hash = hash_password(payload.new_password)
    db.query(RefreshToken).filter(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)).update({"revoked_at": now})
    record_audit_log(
        db,
        action="auth.password_reset_completed",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"status": "password_updated"}


@router.post("/email-verification/resend")
def resend_email_verification(payload: PasswordResetRequestPayload, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if user and not user.is_verified:
        token = create_scoped_token("email_verify", user.email, user.id, minutes=60 * 24)
        notify_user(
            db,
            user_id=user.id,
            title="Verify Your Email Address",
            message=f"Confirm your email address within 24 hours: {settings.FRONTEND_URL}/verify-email?token={token}",
            category="security",
        )
        db.commit()
    return {"status": "If an unverified account exists for that email, a new verification link has been sent."}


@router.post("/email-verification/send")
def send_email_verification(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    token = create_scoped_token("email_verify", current_user.email, current_user.id, minutes=60 * 24)
    notify_user(
        db,
        user_id=current_user.id,
        title="Verify Your Email Address",
        message=f"Confirm your email at {settings.FRONTEND_URL}/verify-email?token={token}",
        category="security",
    )
    db.commit()
    resp: dict = {"status": "verification_sent"}
    if settings.APP_ENV.lower() != "production":
        resp["dev_verify_token"] = token
    return resp


@router.post("/email-verification/confirm")
def confirm_email_verification(payload: EmailVerifyConfirmPayload, db: Session = Depends(get_db)):
    try:
        claims = decode_scoped_token(payload.token, "email_verify")
        user = db.get(User, claims.get("sub"))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid or expired email verification token.")
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    user.is_verified = True
    record_audit_log(db, action="auth.email_verified", resource_type="user", resource_id=user.id, actor_user_id=user.id)
    db.commit()
    return {"is_verified": True}


@router.get("/sessions")
def list_active_sessions(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    tokens = (
        db.query(RefreshToken)
        .filter(RefreshToken.user_id == current_user.id, RefreshToken.revoked_at.is_(None), RefreshToken.expires_at > now)
        .order_by(RefreshToken.created_at.desc())
        .all()
    )
    return [
        {
            "id": t.id,
            "ip_address": t.ip_address,
            "user_agent": t.user_agent,
            "created_at": t.created_at.isoformat() if t.created_at else None,
            "expires_at": t.expires_at.isoformat() if t.expires_at else None,
        }
        for t in tokens
    ]


@router.delete("/sessions/{session_id}")
def revoke_session(session_id: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rt = db.query(RefreshToken).filter(RefreshToken.id == session_id, RefreshToken.user_id == current_user.id).first()
    if not rt:
        raise HTTPException(status_code=404, detail="Session not found.")
    rt.revoked_at = datetime.now(timezone.utc)
    record_audit_log(db, action="auth.session_revoked", resource_type="refresh_token", resource_id=rt.id, actor_user_id=current_user.id)
    db.commit()
    return {"id": rt.id, "status": "revoked"}


@router.get("/data-export")
def export_personal_data(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """GDPR / NDPA personal & academic profile data portability export."""
    students = db.query(Student).filter(Student.user_id == current_user.id).all()
    record_audit_log(db, action="privacy.data_export", resource_type="user", resource_id=current_user.id, actor_user_id=current_user.id)
    db.commit()
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "user": _serialize_user(db, current_user),
        "student_profiles": [
            {
                "id": s.id,
                "institution_id": s.institution_id,
                "student_number": s.student_number,
                "full_name": s.full_name,
                "status": s.status,
                "admission_year": s.admission_year,
            }
            for s in students
        ],
    }


@router.post("/deactivate")
def deactivate_own_account(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Deactivate user login while preserving lawful institutional academic records."""
    if current_user.role == "super_admin":
        raise HTTPException(status_code=400, detail="Platform super admin cannot self-deactivate.")
    now = datetime.now(timezone.utc)
    current_user.is_active = False
    db.query(RefreshToken).filter(RefreshToken.user_id == current_user.id, RefreshToken.revoked_at.is_(None)).update({"revoked_at": now})
    record_audit_log(db, action="privacy.account_deactivated", resource_type="user", resource_id=current_user.id, actor_user_id=current_user.id)
    db.commit()
    return {"status": "deactivated"}


@router.delete("/me")
def delete_own_account(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Permanently delete the authenticated user's login while preserving institutional records."""
    if current_user.role == "super_admin":
        raise HTTPException(status_code=400, detail="Platform super admin cannot self-delete.")
    user_id = current_user.id
    record_audit_log(
        db,
        action="privacy.account_deleted",
        resource_type="user",
        resource_id=user_id,
        actor_user_id=user_id,
    )
    db.delete(current_user)
    db.commit()
    return {"status": "deleted", "user_id": user_id}
