from typing import Any, Dict, List
from fastapi import APIRouter, Depends
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.database.models import (
    AIInsight,
    Anomaly,
    Incident,
    InfrastructureMetric,
    RecoveryAction,
    Service,
    SystemEvent,
    User,
)
from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.common import APIResponse

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=APIResponse[Dict[str, Any]])
def get_dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    services = db.scalars(
        select(Service).where(Service.user_id == current_user.id).order_by(Service.created_at.asc())
    ).all()

    status_counts = {"HEALTHY": 0, "WARNING": 0, "CRITICAL": 0, "DOWN": 0}
    source_counts = {"DEMONSTRATION": 0, "REAL_TELEMETRY": 0}
    for svc in services:
        status_counts[svc.status] = status_counts.get(svc.status, 0) + 1
        source_counts[svc.data_source] = source_counts.get(svc.data_source, 0) + 1

    active_incidents = db.scalars(
        select(Incident)
        .where(
            Incident.user_id == current_user.id,
            Incident.status.in_(("OPEN", "INVESTIGATING", "RECOVERING")),
        )
        .order_by(desc(Incident.created_at))
        .limit(10)
    ).all()

    total_incidents = db.scalar(
        select(func.count(Incident.id)).where(Incident.user_id == current_user.id)
    ) or 0
    resolved_incidents = db.scalar(
        select(func.count(Incident.id)).where(
            Incident.user_id == current_user.id, Incident.status == "RESOLVED"
        )
    ) or 0
    unack_anomalies = db.scalar(
        select(func.count(Anomaly.id)).where(
            Anomaly.user_id == current_user.id, Anomaly.is_acknowledged.is_(False)
        )
    ) or 0
    pending_recoveries = db.scalar(
        select(func.count(RecoveryAction.id)).where(
            RecoveryAction.user_id == current_user.id,
            RecoveryAction.execution_status.in_(("PENDING_APPROVAL", "APPROVED")),
        )
    ) or 0

    recent_metrics = db.scalars(
        select(InfrastructureMetric)
        .where(InfrastructureMetric.user_id == current_user.id)
        .order_by(desc(InfrastructureMetric.recorded_at))
        .limit(60)
    ).all()

    svc_name_map = {s.id: s.name for s in services}

    metric_series: List[Dict[str, Any]] = [
        {
            "id": str(m.id),
            "service_id": str(m.service_id),
            "service_name": svc_name_map.get(m.service_id, "Unknown"),
            "cpu_usage": m.cpu_usage,
            "memory_usage": m.memory_usage,
            "network_traffic_mbps": m.network_traffic_mbps,
            "response_time_ms": m.response_time_ms,
            "status": m.status,
            "data_source": m.data_source,
            "recorded_at": m.recorded_at.isoformat(),
        }
        for m in reversed(recent_metrics)
    ]

    recent_events = db.scalars(
        select(SystemEvent)
        .where(SystemEvent.user_id == current_user.id)
        .order_by(desc(SystemEvent.occurred_at))
        .limit(8)
    ).all()

    latest_insight = db.scalar(
        select(AIInsight)
        .where(AIInsight.user_id == current_user.id)
        .order_by(desc(AIInsight.created_at))
    )

    avg_cpu = round(sum(s.cpu_usage for s in services) / len(services), 1) if services else 0.0
    avg_mem = round(sum(s.memory_usage for s in services) / len(services), 1) if services else 0.0
    avg_resp = round(sum(s.response_time_ms for s in services) / len(services), 1) if services else 0.0
    avg_avail = round(sum(s.availability_pct for s in services) / len(services), 2) if services else 0.0

    overall_status = "HEALTHY"
    if status_counts["DOWN"] > 0 or status_counts["CRITICAL"] > 0:
        overall_status = "CRITICAL"
    elif status_counts["WARNING"] > 0:
        overall_status = "DEGRADED"

    return APIResponse(
        message="Dashboard overview retrieved.",
        data={
            "overall_status": overall_status,
            "total_services": len(services),
            "status_counts": status_counts,
            "data_source_counts": source_counts,
            "averages": {
                "cpu_usage": avg_cpu,
                "memory_usage": avg_mem,
                "response_time_ms": avg_resp,
                "availability_pct": avg_avail,
            },
            "counters": {
                "active_incidents": len(active_incidents),
                "total_incidents": total_incidents,
                "resolved_incidents": resolved_incidents,
                "unacknowledged_anomalies": unack_anomalies,
                "pending_recoveries": pending_recoveries,
            },
            "services": [
                {
                    "id": str(s.id),
                    "service_key": s.service_key,
                    "name": s.name,
                    "status": s.status,
                    "cpu_usage": s.cpu_usage,
                    "memory_usage": s.memory_usage,
                    "network_traffic_mbps": s.network_traffic_mbps,
                    "response_time_ms": s.response_time_ms,
                    "availability_pct": s.availability_pct,
                    "data_source": s.data_source,
                    "last_checked_at": s.last_checked_at.isoformat(),
                }
                for s in services
            ],
            "active_incidents": [
                {
                    "id": str(i.id),
                    "incident_code": i.incident_code,
                    "title": i.title,
                    "severity": i.severity,
                    "status": i.status,
                    "service_id": str(i.service_id),
                    "service_name": svc_name_map.get(i.service_id, "Unknown"),
                    "recommended_action": i.recommended_action,
                    "data_source": i.data_source,
                    "created_at": i.created_at.isoformat(),
                }
                for i in active_incidents
            ],
            "metric_series": metric_series,
            "recent_events": [
                {
                    "id": str(e.id),
                    "event_type": e.event_type,
                    "severity": e.severity,
                    "title": e.title,
                    "details": e.details,
                    "data_source": e.data_source,
                    "occurred_at": e.occurred_at.isoformat(),
                }
                for e in recent_events
            ],
            "latest_insight": (
                {
                    "id": str(latest_insight.id),
                    "title": latest_insight.title,
                    "summary": latest_insight.summary,
                    "is_demonstration": latest_insight.is_demonstration,
                    "provider": latest_insight.provider,
                    "created_at": latest_insight.created_at.isoformat(),
                }
                if latest_insight
                else None
            ),
        },
    )
