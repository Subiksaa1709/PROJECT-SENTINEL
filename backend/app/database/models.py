from datetime import datetime, timezone
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


JSONVariant = JSON().with_variant(JSONB(), "postgresql")


class UTCDateTime(TypeDecorator):
    """Timezone-aware DateTime that preserves UTC across PostgreSQL and SQLite."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: Optional[datetime], dialect: Any) -> Optional[datetime]:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: Optional[datetime], dialect: Any) -> Optional[datetime]:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """1. Users — isolated multi-tenant operator accounts."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(64), nullable=False, default="SRE Operator")
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Configurable per-user AI provider and operational thresholds
    ai_provider: Mapped[str] = mapped_column(String(64), nullable=False, default="demonstration")
    ai_api_key: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    ai_model: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    ai_base_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    preferences_json: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, nullable=False, default=dict)

    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now, onupdate=utc_now)

    services: Mapped[List["Service"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    incidents: Mapped[List["Incident"]] = relationship(back_populates="owner", cascade="all, delete-orphan")


class RevokedToken(Base):
    """Tracks logged-out JWT JTIs for secure token invalidation."""

    __tablename__ = "revoked_tokens"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    jti: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    revoked_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)


class Service(Base):
    """2. Services — monitored infrastructure/application services owned by a user."""

    __tablename__ = "services"
    __table_args__ = (
        UniqueConstraint("user_id", "service_key", name="uq_services_user_service_key"),
        Index("ix_services_user_status", "user_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    service_key: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    environment: Mapped[str] = mapped_column(String(50), nullable=False, default="production")
    endpoint_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    tier: Mapped[str] = mapped_column(String(50), nullable=False, default="core")
    dependencies_json: Mapped[List[str]] = mapped_column(JSONVariant, nullable=False, default=list)

    status: Mapped[str] = mapped_column(String(32), nullable=False, default="HEALTHY")
    cpu_usage: Mapped[float] = mapped_column(Float, nullable=False, default=30.0)
    memory_usage: Mapped[float] = mapped_column(Float, nullable=False, default=42.0)
    network_traffic_mbps: Mapped[float] = mapped_column(Float, nullable=False, default=125.0)
    response_time_ms: Mapped[float] = mapped_column(Float, nullable=False, default=110.0)
    availability_pct: Mapped[float] = mapped_column(Float, nullable=False, default=99.98)

    data_source: Mapped[str] = mapped_column(String(32), nullable=False, default="DEMONSTRATION")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_checked_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now, onupdate=utc_now)

    owner: Mapped["User"] = relationship(back_populates="services")
    metrics: Mapped[List["InfrastructureMetric"]] = relationship(back_populates="service", cascade="all, delete-orphan")
    anomalies: Mapped[List["Anomaly"]] = relationship(back_populates="service", cascade="all, delete-orphan")
    incidents: Mapped[List["Incident"]] = relationship(back_populates="service", cascade="all, delete-orphan")


class InfrastructureMetric(Base):
    """3. Infrastructure Metrics — time-series snapshots per service."""

    __tablename__ = "infrastructure_metrics"
    __table_args__ = (
        Index("ix_metrics_user_service_time", "user_id", "service_id", "recorded_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True)

    status: Mapped[str] = mapped_column(String(32), nullable=False)
    cpu_usage: Mapped[float] = mapped_column(Float, nullable=False)
    memory_usage: Mapped[float] = mapped_column(Float, nullable=False)
    network_traffic_mbps: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    response_time_ms: Mapped[float] = mapped_column(Float, nullable=False)
    availability_pct: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)
    data_source: Mapped[str] = mapped_column(String(32), nullable=False, default="DEMONSTRATION")
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, nullable=False, default=dict)
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now, index=True)

    service: Mapped["Service"] = relationship(back_populates="metrics")


class OperationalLog(Base):
    """4. Operational Logs — structured operational log stream."""

    __tablename__ = "operational_logs"
    __table_args__ = (
        Index("ix_logs_user_level_time", "user_id", "level", "logged_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("services.id", ondelete="SET NULL"), nullable=True, index=True)

    level: Mapped[str] = mapped_column(String(24), nullable=False, default="INFO")
    source: Mapped[str] = mapped_column(String(120), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    context_json: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, nullable=False, default=dict)
    data_source: Mapped[str] = mapped_column(String(32), nullable=False, default="DEMONSTRATION")
    logged_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now, index=True)


class SystemEvent(Base):
    """5. System Events — lifecycle, threshold, monitoring, and audit events."""

    __tablename__ = "system_events"
    __table_args__ = (
        Index("ix_events_user_type_time", "user_id", "event_type", "occurred_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("services.id", ondelete="SET NULL"), nullable=True, index=True)

    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False, default="INFO")
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False, default="")
    payload_json: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, nullable=False, default=dict)
    data_source: Mapped[str] = mapped_column(String(32), nullable=False, default="DEMONSTRATION")
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now, index=True)


class Anomaly(Base):
    """6. Anomalies — threshold and statistical deviations detected on metrics."""

    __tablename__ = "anomalies"
    __table_args__ = (
        Index("ix_anomalies_user_severity_time", "user_id", "severity", "detected_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True)

    metric_name: Mapped[str] = mapped_column(String(64), nullable=False)
    observed_value: Mapped[str] = mapped_column(String(64), nullable=False)
    expected_threshold: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False)
    issue_key: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    statistical_context: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, nullable=False, default=dict)
    is_acknowledged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    data_source: Mapped[str] = mapped_column(String(32), nullable=False, default="DEMONSTRATION")
    detected_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now, index=True)

    service: Mapped["Service"] = relationship(back_populates="anomalies")


class Incident(Base):
    """7. Incidents — operational incidents linked to a service and user."""

    __tablename__ = "incidents"
    __table_args__ = (
        Index("ix_incidents_user_status_sev", "user_id", "status", "severity"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True)

    incident_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    issue_key: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="OPEN")
    recommended_action: Mapped[str] = mapped_column(String(64), nullable=False, default="RESTART_SERVICE")
    confidence_level: Mapped[str] = mapped_column(String(24), nullable=False, default="MEDIUM")
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    verification_outcome: Mapped[Optional[str]] = mapped_column(String(48), nullable=True)
    data_source: Mapped[str] = mapped_column(String(32), nullable=False, default="DEMONSTRATION")

    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now, index=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now, onupdate=utc_now)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)

    owner: Mapped["User"] = relationship(back_populates="incidents")
    service: Mapped["Service"] = relationship(back_populates="incidents")
    timeline: Mapped[List["IncidentTimeline"]] = relationship(back_populates="incident", cascade="all, delete-orphan", order_by="IncidentTimeline.created_at")
    root_causes: Mapped[List["RootCauseAnalysis"]] = relationship(back_populates="incident", cascade="all, delete-orphan")
    recovery_actions: Mapped[List["RecoveryAction"]] = relationship(back_populates="incident", cascade="all, delete-orphan")


class IncidentTimeline(Base):
    """8. Incident Timeline — chronological investigation and transition entries."""

    __tablename__ = "incident_timeline"
    __table_args__ = (
        Index("ix_timeline_incident_time", "incident_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    incident_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)

    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    actor: Mapped[str] = mapped_column(String(150), nullable=False)
    from_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    to_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)

    incident: Mapped["Incident"] = relationship(back_populates="timeline")


class RootCauseAnalysis(Base):
    """9. Root Cause Analysis — evidence-backed probable root causes."""

    __tablename__ = "root_cause_analyses"
    __table_args__ = (
        Index("ix_rca_user_incident", "user_id", "incident_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    incident_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True)

    detected_issue: Mapped[str] = mapped_column(String(200), nullable=False)
    probable_root_cause: Mapped[str] = mapped_column(Text, nullable=False)
    is_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    confidence_level: Mapped[str] = mapped_column(String(24), nullable=False)
    confidence_rationale: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str] = mapped_column(String(64), nullable=False)
    supporting_evidence: Mapped[List[Dict[str, Any]]] = mapped_column(JSONVariant, nullable=False, default=list)
    analysis_source: Mapped[str] = mapped_column(String(32), nullable=False, default="RULE_ENGINE")

    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now, onupdate=utc_now)

    incident: Mapped["Incident"] = relationship(back_populates="root_causes")


class AIInsight(Base):
    """10. AI Insights — LLM or clearly labeled demonstration AI diagnostics."""

    __tablename__ = "ai_insights"
    __table_args__ = (
        Index("ix_ai_insights_user_type_time", "user_id", "insight_type", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("services.id", ondelete="SET NULL"), nullable=True, index=True)
    incident_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True, index=True)
    anomaly_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), ForeignKey("anomalies.id", ondelete="SET NULL"), nullable=True, index=True)

    insight_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    recommendations: Mapped[List[str]] = mapped_column(JSONVariant, nullable=False, default=list)
    confidence_note: Mapped[str] = mapped_column(Text, nullable=False, default="Hypothesis pending supporting evidence verification.")
    provider: Mapped[str] = mapped_column(String(64), nullable=False, default="demonstration")
    model_name: Mapped[str] = mapped_column(String(128), nullable=False, default="sentinel-deterministic-fallback")
    is_demonstration: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    evidence_refs: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now, index=True)


class RecoveryAction(Base):
    """11. Recovery Actions — approval-gated simulated recovery requests."""

    __tablename__ = "recovery_actions"
    __table_args__ = (
        Index("ix_recovery_actions_user_status", "user_id", "execution_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    incident_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True)

    action_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    requires_approval: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    approval_status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING_APPROVAL")
    execution_status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING_APPROVAL")

    requested_by: Mapped[str] = mapped_column(String(150), nullable=False)
    approved_by: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    result_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    before_metrics: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, nullable=False, default=dict)
    after_metrics: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, nullable=False, default=dict)

    created_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now, onupdate=utc_now)
    executed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime, nullable=True)

    incident: Mapped["Incident"] = relationship(back_populates="recovery_actions")
    history_entries: Mapped[List["RecoveryHistory"]] = relationship(back_populates="recovery_action", cascade="all, delete-orphan")
    verifications: Mapped[List["RecoveryVerification"]] = relationship(back_populates="recovery_action", cascade="all, delete-orphan")


class RecoveryHistory(Base):
    """12. Recovery History — immutable audit log of every simulated recovery stage."""

    __tablename__ = "recovery_history"
    __table_args__ = (
        Index("ix_recovery_history_user_time", "user_id", "recorded_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    recovery_action_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("recovery_actions.id", ondelete="CASCADE"), nullable=False, index=True)
    incident_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True)

    event_stage: Mapped[str] = mapped_column(String(48), nullable=False)
    actor: Mapped[str] = mapped_column(String(150), nullable=False)
    status_snapshot: Mapped[str] = mapped_column(String(48), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    before_metrics: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, nullable=False, default=dict)
    after_metrics: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, nullable=False, default=dict)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    recorded_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)

    recovery_action: Mapped["RecoveryAction"] = relationship(back_populates="history_entries")


class RecoveryVerification(Base):
    """13. Recovery Verification — post-recovery health checks and before/after comparisons."""

    __tablename__ = "recovery_verifications"
    __table_args__ = (
        Index("ix_recovery_verif_user_time", "user_id", "verified_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    recovery_action_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("recovery_actions.id", ondelete="CASCADE"), nullable=False, index=True)
    incident_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    service_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("services.id", ondelete="CASCADE"), nullable=False, index=True)

    outcome: Mapped[str] = mapped_column(String(48), nullable=False)
    service_status: Mapped[str] = mapped_column(String(32), nullable=False)
    checks_json: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, nullable=False, default=dict)
    before_metrics: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, nullable=False, default=dict)
    after_metrics: Mapped[Dict[str, Any]] = mapped_column(JSONVariant, nullable=False, default=dict)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    verified_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False, default=utc_now)

    recovery_action: Mapped["RecoveryAction"] = relationship(back_populates="verifications")
