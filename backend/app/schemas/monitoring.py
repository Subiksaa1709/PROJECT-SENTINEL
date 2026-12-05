from datetime import datetime
from typing import Any, Dict, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class MetricOverride(BaseModel):
    status: Optional[str] = Field(default=None, pattern=r"^(HEALTHY|WARNING|CRITICAL|DOWN)$")
    cpu_usage: Optional[float] = Field(default=None, ge=0, le=100)
    memory_usage: Optional[float] = Field(default=None, ge=0, le=100)
    network_traffic_mbps: Optional[float] = Field(default=None, ge=0, le=10000)
    response_time_ms: Optional[float] = Field(default=None, ge=0, le=60000)
    availability_pct: Optional[float] = Field(default=None, ge=0, le=100)


class MonitoringRunRequest(BaseModel):
    simulate_anomaly: bool = False
    target_service_id: Optional[UUID] = None
    overrides: Optional[MetricOverride] = None


class TelemetryIngestRequest(BaseModel):
    service_id: UUID
    cpu_usage: float = Field(ge=0, le=100)
    memory_usage: float = Field(ge=0, le=100)
    network_traffic_mbps: float = Field(default=0.0, ge=0, le=100000)
    response_time_ms: float = Field(ge=0, le=120000)
    availability_pct: float = Field(default=100.0, ge=0, le=100)
    status: Optional[str] = Field(default=None, pattern=r"^(HEALTHY|WARNING|CRITICAL|DOWN)$")
    metadata_json: Dict[str, Any] = Field(default_factory=dict)


class LogCreateRequest(BaseModel):
    service_id: Optional[UUID] = None
    level: str = Field(default="INFO", pattern=r"^(INFO|WARN|ERROR|CRITICAL)$")
    source: str = Field(min_length=2, max_length=120)
    message: str = Field(min_length=2, max_length=2000)
    data_source: str = Field(default="REAL_TELEMETRY", pattern=r"^(DEMONSTRATION|REAL_TELEMETRY)$")
    context_json: Dict[str, Any] = Field(default_factory=dict)


class InfrastructureMetricOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    service_id: UUID
    status: str
    cpu_usage: float
    memory_usage: float
    network_traffic_mbps: float
    response_time_ms: float
    availability_pct: float
    data_source: str
    metadata_json: Dict[str, Any]
    recorded_at: datetime


class OperationalLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    service_id: Optional[UUID] = None
    level: str
    source: str
    message: str
    context_json: Dict[str, Any]
    data_source: str
    logged_at: datetime


class SystemEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    service_id: Optional[UUID] = None
    event_type: str
    severity: str
    title: str
    details: str
    payload_json: Dict[str, Any]
    data_source: str
    occurred_at: datetime
