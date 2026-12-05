from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.database.models import RevokedToken, User
from app.schemas.auth import AuthTokenResponse, UserLoginRequest, UserPublic, UserRegisterRequest
from app.services.seed_service import seed_user_workspace


def to_user_public(user: User) -> UserPublic:
    return UserPublic(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        ai_provider=user.ai_provider,
        ai_model=user.ai_model,
        ai_base_url=user.ai_base_url,
        has_ai_api_key=bool(user.ai_api_key),
        preferences_json=user.preferences_json or {},
        created_at=user.created_at,
    )


def register_user(db: Session, payload: UserRegisterRequest) -> AuthTokenResponse:
    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An account with email '{normalized_email}' is already registered.",
        )

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        role=payload.role.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
        ai_provider="demonstration",
        preferences_json={
            "cpu_warning_threshold": 70.0,
            "cpu_critical_threshold": 95.0,
            "memory_warning_threshold": 75.0,
            "memory_critical_threshold": 95.0,
            "response_warning_threshold": 300.0,
            "response_critical_threshold": 1200.0,
        },
    )
    db.add(user)
    db.flush()

    seed_user_workspace(db, user)
    db.commit()
    db.refresh(user)

    token, _jti, expires_at = create_access_token(str(user.id), user.email)
    return AuthTokenResponse(
        access_token=token,
        expires_at=expires_at,
        user=to_user_public(user),
    )


def login_user(db: Session, payload: UserLoginRequest) -> AuthTokenResponse:
    normalized_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled.",
        )

    token, _jti, expires_at = create_access_token(str(user.id), user.email)
    return AuthTokenResponse(
        access_token=token,
        expires_at=expires_at,
        user=to_user_public(user),
    )


def logout_token(db: Session, user: User, jti: str, expires_at: datetime) -> None:
    existing = db.scalar(select(RevokedToken).where(RevokedToken.jti == jti))
    if existing is None:
        db.add(
            RevokedToken(
                jti=jti,
                user_id=user.id,
                expires_at=expires_at,
                revoked_at=datetime.now(timezone.utc),
            )
        )
        db.commit()
