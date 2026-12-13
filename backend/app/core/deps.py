from typing import Iterable
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import InstitutionMembership, User

bearer_scheme = HTTPBearer(auto_error=False)

PLATFORM_ADMIN_ROLES = {"super_admin", "finance_officer", "support_officer", "security_admin"}


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
        )
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = payload.get("sub")
        if not user_id:
            raise ValueError("Missing subject")
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
        )

    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or does not exist.",
        )
    return user


def require_platform_roles(allowed_roles: Iterable[str]):
    allowed = set(allowed_roles)

    def _guard(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
        if current_user.role not in allowed and current_user.role != "super_admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient platform permissions for this action.",
            )
        apply_pg_platform_bypass(db)
        return current_user

    return _guard


def assert_institution_access(
    db: Session,
    user: User,
    institution_id: str,
    allowed_roles: Iterable[str] | None = None,
) -> InstitutionMembership | None:
    """Enforce strict multi-tenant isolation for institutional endpoints."""
    if user.role == "super_admin":
        _apply_pg_rls_context(db, institution_id)
        return None

    membership = (
        db.query(InstitutionMembership)
        .filter(
            InstitutionMembership.user_id == user.id,
            InstitutionMembership.institution_id == institution_id,
            InstitutionMembership.is_active.is_(True),
        )
        .first()
    )
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this institution's workspace.",
        )
    if allowed_roles is not None and membership.role not in set(allowed_roles):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{membership.role}' is not authorized for this institutional operation.",
        )
    _apply_pg_rls_context(db, institution_id)
    return membership


def _apply_pg_rls_context(db: Session, institution_id: str) -> None:
    """When connected to PostgreSQL, set session GUC for Row-Level Security policies."""
    bind = db.get_bind()
    if bind and bind.dialect.name == "postgresql":
        db.execute(text("SELECT set_config('app.current_institution_id', :inst_id, true)"), {"inst_id": institution_id})


def apply_pg_platform_bypass(db: Session) -> None:
    """Allow authorized platform-admin or public-verification cross-tenant queries under fail-closed RLS."""
    bind = db.get_bind()
    if bind and bind.dialect.name == "postgresql":
        db.execute(text("SELECT set_config('app.is_platform_bypass', 'true', true)"))


def get_client_ip(request: Request | None) -> str | None:
    if request is None:
        return None
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None
