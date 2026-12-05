from datetime import datetime
from typing import List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class ServiceCreateRequest(BaseModel):
    service_key: str = Field(min_length=2, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")
    name: str = Field(min_length=2, max_length=150)
    description: str = Field(default="", max_length=1000)
    environment: str = Field(default="production", max_length=50)
    endpoint_url: Optional[str] = Field(default=None, max_length=512)
    tier: str = Field(default="core", max_length=50)
    dependencies_json: List[str] = Field(default_factory=list)
    data_source: str = Field(default="DEMONSTRATION", pattern=r"^(DEMONSTRATION|REAL_TELEMETRY)$")


class ServiceUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    description: Optional[str] = Field(default=None, max_length=1000)
    environment: Optional[str] = Field(default=None, max_length=50)
    endpoint_url: Optional[str] = Field(default=None, max_length=512)
    tier: Optional[str] = Field(default=None, max_length=50)
    dependencies_json: Optional[List[str]] = None
    is_active: Optional[bool] = None


class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    service_key: str
    name: str
    description: str
    environment: str
    endpoint_url: Optional[str] = None
    tier: str
    dependencies_json: List[str]
    status: str
    cpu_usage: float
    memory_usage: float
    network_traffic_mbps: float
    response_time_ms: float
    availability_pct: float
    data_source: str
    is_active: bool
    last_checked_at: datetime
    created_at: datetime
    updated_at: datetime
