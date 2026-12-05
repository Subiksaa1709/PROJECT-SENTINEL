from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized application configuration loaded from environment variables."""

    app_name: str = "Project Sentinel AIOps API"
    app_version: str = "2.0.0"
    environment: str = "development"
    log_level: str = "INFO"

    database_url: str = "sqlite:///./sentinel_local.db"
    secret_key: str = "dev-insecure-change-me-in-production-sentinel-2026"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    ai_provider: str = "demonstration"
    ai_api_key: str = ""
    ai_model: str = ""
    ai_base_url: str = ""

    frontend_url: str = "http://localhost:5173"
    max_metrics_history_per_service: int = 200

    # Default operational monitoring thresholds (ported from existing Sentinel settings)
    cpu_warning_threshold: float = 70.0
    cpu_high_threshold: float = 85.0
    cpu_critical_threshold: float = 95.0
    cpu_spike_delta: float = 25.0

    memory_warning_threshold: float = 75.0
    memory_high_threshold: float = 88.0
    memory_critical_threshold: float = 95.0
    memory_spike_delta: float = 20.0

    response_warning_threshold: float = 300.0
    response_high_threshold: float = 600.0
    response_critical_threshold: float = 1200.0
    response_spike_delta: float = 250.0
    response_spike_ratio: float = 1.8

    network_warning_threshold: float = 450.0
    network_high_threshold: float = 750.0
    network_critical_threshold: float = 950.0
    network_spike_delta: float = 200.0

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins(self) -> List[str]:
        origins = [o.strip() for o in self.frontend_url.split(",") if o.strip()]
        for default_origin in ("http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000"):
            if default_origin not in origins:
                origins.append(default_origin)
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
