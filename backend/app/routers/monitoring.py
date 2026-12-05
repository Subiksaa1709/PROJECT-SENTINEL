from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database.models import InfrastructureMetric, OperationalLog, Service, SystemEvent, User
from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.common import APIResponse
from app.schemas.monitoring import (
    InfrastructureMetricOut,
    LogCreateRequest,
    MonitoringRunRequest,
    OperationalLogOut,
    SystemEventOut,
    TelemetryIngestRequest,
)
from app.services.monitoring_service import ingest_real_telemetry, run_monitoring_cycle

router = APIRouter(prefix="/api/monitoring", tags=["Monitoring"])


@router.get("/metrics", response_model=APIResponse[List[InfrastructureMetricOut]])
def list_metrics(
    service_id: Optional[UUID] = Query(default=None),
    data_source: Optional[str] = Query(default=None),
    limit: int = Query(default=120, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(InfrastructureMetric).where(InfrastructureMetric.user_id == current_user.id)
    if service_id:
        stmt = stmt.where(InfrastructureMetric.service_id == service_id)
    if data_source:
        stmt = stmt.where(InfrastructureMetric.data_source == data_source.upper())
    rows = db.scalars(stmt.order_by(desc(InfrastructureMetric.recorded_at)).limit(limit)).all()
    return APIResponse(
        message="Infrastructure metrics retrieved.",
        data=[InfrastructureMetricOut.model_validate(r) for r in reversed(rows)],
    )


@router.post("/run", response_model=APIResponse[Dict[str, Any]])
def trigger_monitoring_run(
    payload: MonitoringRunRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = run_monitoring_cycle(db, current_user, payload)
    return APIResponse(message="Simulated monitoring cycle completed.", data=result)


@router.post("/ingest", response_model=APIResponse[Dict[str, Any]], status_code=201)
def ingest_telemetry(
    payload: TelemetryIngestRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = ingest_real_telemetry(db, current_user, payload)
    return APIResponse(message="Real telemetry ingested successfully.", data=result)


@router.get("/logs", response_model=APIResponse[List[OperationalLogOut]])
def list_logs(
    service_id: Optional[UUID] = Query(default=None),
    level: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(OperationalLog).where(OperationalLog.user_id == current_user.id)
    if service_id:
        stmt = stmt.where(OperationalLog.service_id == service_id)
    if level:
        stmt = stmt.where(OperationalLog.level == level.upper())
    rows = db.scalars(stmt.order_by(desc(OperationalLog.logged_at)).limit(limit)).all()
    if q:
        needle = q.strip().lower()
        rows = [r for r in rows if needle in r.message.lower() or needle in r.source.lower()]
    return APIResponse(
        message="Operational logs retrieved.",
        data=[OperationalLogOut.model_validate(r) for r in rows],
    )


@router.post("/logs", response_model=APIResponse[OperationalLogOut], status_code=201)
def create_log(
    payload: LogCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.service_id:
        svc = db.scalar(
            select(Service).where(Service.id == payload.service_id, Service.user_id == current_user.id)
        )
        if svc is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found.")

    entry = OperationalLog(
        user_id=current_user.id,
        service_id=payload.service_id,
        level=payload.level,
        source=payload.source.strip(),
        message=payload.message.strip(),
        context_json=payload.context_json,
        data_source=payload.data_source,
        logged_at=datetime.now(timezone.utc),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return APIResponse(message="Operational log recorded.", data=OperationalLogOut.model_validate(entry))


@router.get("/events", response_model=APIResponse[List[SystemEventOut]])
def list_events(
    service_id: Optional[UUID] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(SystemEvent).where(SystemEvent.user_id == current_user.id)
    if service_id:
        stmt = stmt.where(SystemEvent.service_id == service_id)
    if severity:
        stmt = stmt.where(SystemEvent.severity == severity.upper())
    rows = db.scalars(stmt.order_by(desc(SystemEvent.occurred_at)).limit(limit)).all()
    return APIResponse(
        message="System events retrieved.",
        data=[SystemEventOut.model_validate(r) for r in rows],
    )
