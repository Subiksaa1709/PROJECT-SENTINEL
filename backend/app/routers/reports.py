import csv
import io
from typing import Any, Dict

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database.models import (
    AIInsight,
    Anomaly,
    Incident,
    InfrastructureMetric,
    RecoveryAction,
    RecoveryVerification,
    Service,
    User,
)
from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.common import APIResponse

router = APIRouter(prefix="/api/reports", tags=["Reports"])


@router.get("/summary", response_model=APIResponse[Dict[str, Any]])
def get_reports_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    services = db.scalars(select(Service).where(Service.user_id == current_user.id)).all()
    incidents = db.scalars(
        select(Incident).where(Incident.user_id == current_user.id).order_by(desc(Incident.created_at))
    ).all()
    anomalies = db.scalars(select(Anomaly).where(Anomaly.user_id == current_user.id)).all()
    recoveries = db.scalars(select(RecoveryAction).where(RecoveryAction.user_id == current_user.id)).all()
    verifications = db.scalars(
        select(RecoveryVerification).where(RecoveryVerification.user_id == current_user.id)
    ).all()
    insights = db.scalars(select(AIInsight).where(AIInsight.user_id == current_user.id)).all()

    by_severity = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
    by_status = {"OPEN": 0, "INVESTIGATING": 0, "RECOVERING": 0, "RESOLVED": 0, "FAILED": 0}
    resolution_minutes = []

    for inc in incidents:
        by_severity[inc.severity] = by_severity.get(inc.severity, 0) + 1
        by_status[inc.status] = by_status.get(inc.status, 0) + 1
        if inc.resolved_at and inc.created_at:
            delta = (inc.resolved_at - inc.created_at).total_seconds() / 60.0
            resolution_minutes.append(max(0.0, round(delta, 2)))

    mttr_minutes = round(sum(resolution_minutes) / len(resolution_minutes), 2) if resolution_minutes else 0.0
    successful_verif = sum(1 for v in verifications if v.outcome == "RECOVERY_SUCCESSFUL")
    verification_rate = round((successful_verif / len(verifications)) * 100.0, 1) if verifications else 0.0

    svc_map = {s.id: s.name for s in services}

    return APIResponse(
        message="Operational report summary generated.",
        data={
            "totals": {
                "services": len(services),
                "incidents": len(incidents),
                "anomalies": len(anomalies),
                "simulated_recoveries": len(recoveries),
                "verifications": len(verifications),
                "ai_insights": len(insights),
            },
            "mttr_minutes": mttr_minutes,
            "recovery_success_rate_pct": verification_rate,
            "incidents_by_severity": by_severity,
            "incidents_by_status": by_status,
            "service_breakdown": [
                {
                    "service_id": str(s.id),
                    "name": s.name,
                    "status": s.status,
                    "data_source": s.data_source,
                    "cpu_usage": s.cpu_usage,
                    "memory_usage": s.memory_usage,
                    "response_time_ms": s.response_time_ms,
                    "availability_pct": s.availability_pct,
                    "incident_count": sum(1 for i in incidents if i.service_id == s.id),
                }
                for s in services
            ],
            "recent_incidents": [
                {
                    "incident_code": i.incident_code,
                    "title": i.title,
                    "service_name": svc_map.get(i.service_id, "Unknown"),
                    "severity": i.severity,
                    "status": i.status,
                    "verification_outcome": i.verification_outcome,
                    "data_source": i.data_source,
                    "created_at": i.created_at.isoformat(),
                    "resolved_at": i.resolved_at.isoformat() if i.resolved_at else None,
                }
                for i in incidents[:25]
            ],
        },
    )


@router.get("/export")
def export_report_csv(
    scope: str = Query(default="incidents", pattern=r"^(incidents|metrics|recovery)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    buf = io.StringIO()
    writer = csv.writer(buf)
    services = {
        s.id: s.name
        for s in db.scalars(select(Service).where(Service.user_id == current_user.id)).all()
    }

    if scope == "incidents":
        writer.writerow(
            [
                "incident_code",
                "title",
                "service",
                "severity",
                "status",
                "recommended_action",
                "verification_outcome",
                "data_source",
                "created_at",
                "resolved_at",
            ]
        )
        rows = db.scalars(
            select(Incident).where(Incident.user_id == current_user.id).order_by(desc(Incident.created_at))
        ).all()
        for r in rows:
            writer.writerow(
                [
                    r.incident_code,
                    r.title,
                    services.get(r.service_id, str(r.service_id)),
                    r.severity,
                    r.status,
                    r.recommended_action,
                    r.verification_outcome or "",
                    r.data_source,
                    r.created_at.isoformat(),
                    r.resolved_at.isoformat() if r.resolved_at else "",
                ]
            )
    elif scope == "metrics":
        writer.writerow(
            [
                "recorded_at",
                "service",
                "status",
                "cpu_usage_pct",
                "memory_usage_pct",
                "network_mbps",
                "response_time_ms",
                "availability_pct",
                "data_source",
            ]
        )
        rows = db.scalars(
            select(InfrastructureMetric)
            .where(InfrastructureMetric.user_id == current_user.id)
            .order_by(desc(InfrastructureMetric.recorded_at))
            .limit(500)
        ).all()
        for r in rows:
            writer.writerow(
                [
                    r.recorded_at.isoformat(),
                    services.get(r.service_id, str(r.service_id)),
                    r.status,
                    r.cpu_usage,
                    r.memory_usage,
                    r.network_traffic_mbps,
                    r.response_time_ms,
                    r.availability_pct,
                    r.data_source,
                ]
            )
    else:
        writer.writerow(
            [
                "action_code",
                "service",
                "action_type",
                "is_simulated",
                "approval_status",
                "execution_status",
                "requested_by",
                "approved_by",
                "result_summary",
                "created_at",
                "executed_at",
            ]
        )
        rows = db.scalars(
            select(RecoveryAction)
            .where(RecoveryAction.user_id == current_user.id)
            .order_by(desc(RecoveryAction.created_at))
        ).all()
        for r in rows:
            writer.writerow(
                [
                    r.action_code,
                    services.get(r.service_id, str(r.service_id)),
                    r.action_type,
                    r.is_simulated,
                    r.approval_status,
                    r.execution_status,
                    r.requested_by,
                    r.approved_by or "",
                    r.result_summary,
                    r.created_at.isoformat(),
                    r.executed_at.isoformat() if r.executed_at else "",
                ]
            )

    buf.seek(0)
    filename = f"sentinel-{scope}-report.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
