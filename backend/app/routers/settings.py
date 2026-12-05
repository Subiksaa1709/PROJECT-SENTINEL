from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.models import User
from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.auth import UserPublic
from app.schemas.common import APIResponse
from app.schemas.settings import SettingsUpdateRequest
from app.services.auth_service import to_user_public

router = APIRouter(prefix="/api/settings", tags=["Settings"])


@router.get("", response_model=APIResponse[UserPublic])
def get_settings_profile(current_user: User = Depends(get_current_user)):
    return APIResponse(message="Settings retrieved.", data=to_user_public(current_user))


@router.patch("", response_model=APIResponse[UserPublic])
def update_settings_profile(
    payload: SettingsUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.role is not None:
        current_user.role = payload.role.strip()
    if payload.ai_provider is not None:
        current_user.ai_provider = payload.ai_provider
    if payload.clear_ai_api_key:
        current_user.ai_api_key = None
    elif payload.ai_api_key is not None and payload.ai_api_key.strip():
        current_user.ai_api_key = payload.ai_api_key.strip()
    if payload.ai_model is not None:
        current_user.ai_model = payload.ai_model.strip() or None
    if payload.ai_base_url is not None:
        current_user.ai_base_url = payload.ai_base_url.strip() or None

    prefs = dict(current_user.preferences_json or {})
    threshold_fields = (
        "cpu_warning_threshold",
        "cpu_critical_threshold",
        "memory_warning_threshold",
        "memory_critical_threshold",
        "response_warning_threshold",
        "response_critical_threshold",
    )
    for field in threshold_fields:
        val = getattr(payload, field)
        if val is not None:
            prefs[field] = val
    current_user.preferences_json = prefs
    current_user.updated_at = datetime.now(timezone.utc)

    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return APIResponse(message="Settings updated.", data=to_user_public(current_user))
