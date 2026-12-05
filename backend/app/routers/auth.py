from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.models import User
from app.database.session import get_db
from app.dependencies.auth import AuthContext, get_current_auth_context, get_current_user
from app.schemas.auth import AuthTokenResponse, UserLoginRequest, UserPublic, UserRegisterRequest
from app.schemas.common import APIResponse
from app.services.auth_service import login_user, logout_token, register_user, to_user_public

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=APIResponse[AuthTokenResponse], status_code=201)
def register(payload: UserRegisterRequest, db: Session = Depends(get_db)):
    data = register_user(db, payload)
    return APIResponse(message="Account registered successfully.", data=data)


@router.post("/login", response_model=APIResponse[AuthTokenResponse])
def login(payload: UserLoginRequest, db: Session = Depends(get_db)):
    data = login_user(db, payload)
    return APIResponse(message="Authenticated successfully.", data=data)


@router.post("/logout", response_model=APIResponse[dict])
def logout(
    ctx: AuthContext = Depends(get_current_auth_context),
    db: Session = Depends(get_db),
):
    logout_token(db, ctx.user, ctx.jti, ctx.expires_at)
    return APIResponse(message="Logged out and token revoked.", data={"revoked": True})


@router.get("/me", response_model=APIResponse[UserPublic])
def me(current_user: User = Depends(get_current_user)):
    return APIResponse(message="Current user profile retrieved.", data=to_user_public(current_user))
