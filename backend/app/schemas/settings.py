from typing import Optional
from pydantic import BaseModel, Field


class SettingsUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    role: Optional[str] = Field(default=None, min_length=2, max_length=64)
    ai_provider: Optional[str] = Field(
        default=None,
        pattern=r"^(demonstration|openai|anthropic|gemini|openai_compatible)$",
    )
    ai_api_key: Optional[str] = Field(default=None, max_length=512)
    clear_ai_api_key: bool = False
    ai_model: Optional[str] = Field(default=None, max_length=128)
    ai_base_url: Optional[str] = Field(default=None, max_length=512)
    cpu_warning_threshold: Optional[float] = Field(default=None, ge=10, le=99)
    cpu_critical_threshold: Optional[float] = Field(default=None, ge=20, le=100)
    memory_warning_threshold: Optional[float] = Field(default=None, ge=10, le=99)
    memory_critical_threshold: Optional[float] = Field(default=None, ge=20, le=100)
    response_warning_threshold: Optional[float] = Field(default=None, ge=50, le=10000)
    response_critical_threshold: Optional[float] = Field(default=None, ge=100, le=30000)
