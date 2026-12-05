from datetime import datetime, timezone
import random
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.models import (
    InfrastructureMetric,
    OperationalLog,
    Service,
    SystemEvent,
    User,
)
from app.schemas.monitoring import MonitoringRunRequest, TelemetryIngestRequest
from app.services.anomaly_service import detect_and_persist_anomalies
from app.services.incident_service import upsert_incident_from_anomalies


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def derive_service_status(
    *,
    user: User,
    current_status: str,
    cpu_usage: float,
    memory_usage: float,
    response_time_ms: float,
) -> str:
    if current_status == "DOWN":
        return "DOWN"

    settings = get_settings()
    prefs = user.preferences_json or {}
    cpu_warn = float(prefs.get("cpu_warning_threshold", settings.cpu_warning_threshold))
    cpu_crit = float(prefs.get("cpu_critical_threshold", settings.cpu_critical_threshold))
    mem_warn = float(prefs.get("memory_warning_threshold", settings.memory_warning_threshold))
    mem_crit = float(prefs.get("memory_critical_threshold", settings.memory_critical_threshold))
    resp_warn = float(prefs.get("response_warning_threshold", settings.response_warning_threshold))
    resp_crit = float(prefs.get("response_critical_threshold", settings.response_critical_threshold))

    if cpu_usage >= cpu_crit or memory_usage >= mem_crit or response_time_ms >= resp_crit:
        return "CRITICAL"
    if cpu_usage >= cpu_warn or memory_usage >= mem_warn or response_time_ms >= resp_warn:
        return "WARNING"
    return "HEALTHY"


def _simulate_next_metrics(
    user: User,
    service: Service,
    should_inject_anomaly: bool,
    overrides: Optional[Dict[str, Any]],
) -> None:
    now = datetime.now(timezone.utc)
    if overrides:
        forced_status = overrides.get("status")
        if forced_status == "DOWN":
            service.status = "DOWN"
            service.cpu_usage = 0.0
            service.memory_usage = 0.0
            service.network_traffic_mbps = 0.0
            service.response_time_ms = 0.0
            service.availability_pct = 0.0
        else:
            if overrides.get("cpu_usage") is not None:
                service.cpu_usage = float(overrides["cpu_usage"])
            if overrides.get("memory_usage") is not None:
                service.memory_usage = float(overrides["memory_usage"])
            if overrides.get("network_traffic_mbps") is not None:
                service.network_traffic_mbps = float(overrides["network_traffic_mbps"])
            if overrides.get("response_time_ms") is not None:
                service.response_time_ms = float(overrides["response_time_ms"])
            if overrides.get("availability_pct") is not None:
                service.availability_pct = float(overrides["availability_pct"])
            service.status = forced_status or derive_service_status(
                user=user,
                current_status="HEALTHY",
                cpu_usage=service.cpu_usage,
                memory_usage=service.memory_usage,
                response_time_ms=service.response_time_ms,
            )
        service.data_source = "DEMONSTRATION"
        service.last_checked_at = now
        return

    if should_inject_anomaly:
        service.cpu_usage = float(random.randint(88, 98))
        service.memory_usage = float(random.randint(79, 94))
        service.network_traffic_mbps = float(random.randint(520, 890))
        service.response_time_ms = float(random.randint(880, 1500))
        service.availability_pct = round(random.uniform(94.5, 98.5), 2)
        service.status = derive_service_status(
            user=user,
            current_status="HEALTHY",
            cpu_usage=service.cpu_usage,
            memory_usage=service.memory_usage,
            response_time_ms=service.response_time_ms,
        )
        service.data_source = "DEMONSTRATION"
        service.last_checked_at = now
        return

    if service.status == "DOWN":
        service.last_checked_at = now
        return

    cpu_cap = 62.0 if service.status == "HEALTHY" else 98.0
    mem_cap = 68.0 if service.status == "HEALTHY" else 97.0
    resp_cap = 240.0 if service.status == "HEALTHY" else 1600.0

    service.cpu_usage = round(_clamp(service.cpu_usage + random.uniform(-4.0, 5.0), 15.0, cpu_cap), 2)
    service.memory_usage = round(_clamp(service.memory_usage + random.uniform(-3.0, 4.0), 22.0, mem_cap), 2)
    service.network_traffic_mbps = round(_clamp(service.network_traffic_mbps + random.uniform(-22.0, 28.0), 40.0, 440.0), 2)
    service.response_time_ms = round(_clamp(service.response_time_ms + random.uniform(-15.0, 18.0), 55.0, resp_cap), 2)
    service.availability_pct = 99.98 if service.status == "HEALTHY" else round(_clamp(service.availability_pct, 92.0, 99.5), 2)
    service.status = derive_service_status(
        user=user,
        current_status="HEALTHY",
        cpu_usage=service.cpu_usage,
        memory_usage=service.memory_usage,
        response_time_ms=service.response_time_ms,
    )
    service.last_checked_at = now


def run_monitoring_cycle(db: Session, user: User, payload: MonitoringRunRequest) -> Dict[str, Any]:
    """Execute a simulated monitoring cycle strictly isolated to the authenticated user."""
    services = db.scalars(
        select(Service)
        .where(Service.user_id == user.id, Service.is_active.is_(True))
        .order_by(Service.created_at.asc())
    ).all()

    if not services:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active services found in your workspace.",
        )

    target_id: Optional[UUID] = payload.target_service_id
    if target_id is not None:
        target_svc = next((s for s in services if s.id == target_id), None)
        if target_svc is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Target service not found in your workspace.",
            )
        if target_svc.data_source == "REAL_TELEMETRY":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Service '{target_svc.name}' is configured for REAL_TELEMETRY. "
                    "Simulated monitoring cycles will not fabricate metrics for live telemetry services."
                ),
            )
        demo_services = [target_svc] if payload.simulate_anomaly or payload.overrides else [
            s for s in services if s.data_source == "DEMONSTRATION"
        ]
        if target_svc not in demo_services:
            demo_services.append(target_svc)
    else:
        demo_services = [s for s in services if s.data_source == "DEMONSTRATION"]
        if not demo_services:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No DEMONSTRATION services are active; REAL_TELEMETRY services only update via /api/monitoring/ingest.",
            )

    anomaly_target_id = target_id
    if payload.simulate_anomaly and anomaly_target_id is None:
        healthy = next((s for s in demo_services if s.status == "HEALTHY"), None)
        anomaly_target_id = (healthy or demo_services[0]).id

    now = datetime.now(timezone.utc)
    overrides_dict = payload.overrides.model_dump(exclude_none=True) if payload.overrides else None

    total_anomalies = 0
    created_incidents = []
    deduplicated_incidents = []

    for svc in demo_services:
        prior = db.scalars(
            select(InfrastructureMetric)
            .where(InfrastructureMetric.user_id == user.id, InfrastructureMetric.service_id == svc.id)
            .order_by(InfrastructureMetric.recorded_at.desc())
            .limit(10)
        ).all()
        prior_ordered = list(reversed(prior))

        is_target = svc.id == anomaly_target_id
        _simulate_next_metrics(
            user=user,
            service=svc,
            should_inject_anomaly=bool(payload.simulate_anomaly and is_target),
            overrides=overrides_dict if is_target else None,
        )

        snapshot = InfrastructureMetric(
            user_id=user.id,
            service_id=svc.id,
            status=svc.status,
            cpu_usage=svc.cpu_usage,
            memory_usage=svc.memory_usage,
            network_traffic_mbps=svc.network_traffic_mbps,
            response_time_ms=svc.response_time_ms,
            availability_pct=svc.availability_pct,
            data_source=svc.data_source,
            metadata_json={"simulated_cycle": True, "injected_anomaly": bool(payload.simulate_anomaly and is_target)},
            recorded_at=now,
        )
        db.add(snapshot)

        anomalies = detect_and_persist_anomalies(db, user, svc, prior_ordered)
        total_anomalies += len(anomalies)

        log_level = "INFO" if svc.status == "HEALTHY" else ("WARN" if svc.status == "WARNING" else "ERROR")
        db.add(
            OperationalLog(
                user_id=user.id,
                service_id=svc.id,
                level=log_level,
                source=svc.service_key,
                message=(
                    f"[{svc.data_source}] Monitoring tick: status={svc.status}, "
                    f"cpu={svc.cpu_usage}%, mem={svc.memory_usage}%, "
                    f"net={svc.network_traffic_mbps}Mbps, latency={svc.response_time_ms}ms."
                ),
                context_json={"status": svc.status, "anomalies": len(anomalies)},
                data_source=svc.data_source,
                logged_at=now,
            )
        )

        if anomalies:
            inc, was_dedup = upsert_incident_from_anomalies(db, user, svc, anomalies)
            if inc is not None:
                entry = {
                    "id": str(inc.id),
                    "incident_code": inc.incident_code,
                    "title": inc.title,
                    "service_id": str(svc.id),
                    "service_name": svc.name,
                    "severity": inc.severity,
                    "status": inc.status,
                }
                if was_dedup:
                    deduplicated_incidents.append(entry)
                else:
                    created_incidents.append(entry)

    db.add(
        SystemEvent(
            user_id=user.id,
            service_id=anomaly_target_id,
            event_type="MONITORING_CYCLE_COMPLETED",
            severity="WARNING" if total_anomalies > 0 else "INFO",
            title="Simulated Monitoring Cycle Completed",
            details=(
                f"Checked {len(demo_services)} demonstration service(s); detected {total_anomalies} anomaly/anomalies; "
                f"opened {len(created_incidents)} new incident(s)."
            ),
            payload_json={"simulated": True, "anomalies_detected": total_anomalies},
            data_source="DEMONSTRATION",
            occurred_at=now,
        )
    )
    db.commit()

    return {
        "checked_at": now.isoformat(),
        "data_source": "DEMONSTRATION",
        "services_checked": len(demo_services),
        "anomalies_detected": total_anomalies,
        "incidents_created": len(created_incidents),
        "created_incidents": created_incidents,
        "deduplicated_incidents": deduplicated_incidents,
    }


def ingest_real_telemetry(db: Session, user: User, payload: TelemetryIngestRequest) -> Dict[str, Any]:
    """Ingest real external infrastructure telemetry and clearly mark records as REAL_TELEMETRY."""
    service = db.scalar(
        select(Service).where(Service.id == payload.service_id, Service.user_id == user.id)
    )
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Service not found in your workspace.",
        )

    prior = db.scalars(
        select(InfrastructureMetric)
        .where(InfrastructureMetric.user_id == user.id, InfrastructureMetric.service_id == service.id)
        .order_by(InfrastructureMetric.recorded_at.desc())
        .limit(10)
    ).all()
    prior_ordered = list(reversed(prior))

    now = datetime.now(timezone.utc)
    service.cpu_usage = payload.cpu_usage
    service.memory_usage = payload.memory_usage
    service.network_traffic_mbps = payload.network_traffic_mbps
    service.response_time_ms = payload.response_time_ms
    service.availability_pct = payload.availability_pct
    service.data_source = "REAL_TELEMETRY"
    service.status = payload.status or derive_service_status(
        user=user,
        current_status="HEALTHY",
        cpu_usage=payload.cpu_usage,
        memory_usage=payload.memory_usage,
        response_time_ms=payload.response_time_ms,
    )
    service.last_checked_at = now

    snapshot = InfrastructureMetric(
        user_id=user.id,
        service_id=service.id,
        status=service.status,
        cpu_usage=service.cpu_usage,
        memory_usage=service.memory_usage,
        network_traffic_mbps=service.network_traffic_mbps,
        response_time_ms=service.response_time_ms,
        availability_pct=service.availability_pct,
        data_source="REAL_TELEMETRY",
        metadata_json=payload.metadata_json,
        recorded_at=now,
    )
    db.add(snapshot)

    anomalies = detect_and_persist_anomalies(db, user, service, prior_ordered)
    incident = None
    if anomalies:
        incident, _ = upsert_incident_from_anomalies(db, user, service, anomalies)

    db.add(
        OperationalLog(
            user_id=user.id,
            service_id=service.id,
            level="INFO" if service.status == "HEALTHY" else "ERROR",
            source=service.service_key,
            message=(
                f"[REAL_TELEMETRY] Ingested telemetry: status={service.status}, "
                f"cpu={service.cpu_usage}%, mem={service.memory_usage}%, latency={service.response_time_ms}ms."
            ),
            context_json=payload.metadata_json,
            data_source="REAL_TELEMETRY",
            logged_at=now,
        )
    )
    db.commit()
    db.refresh(snapshot)

    return {
        "metric_id": str(snapshot.id),
        "service_id": str(service.id),
        "data_source": "REAL_TELEMETRY",
        "status": service.status,
        "anomalies_detected": len(anomalies),
        "incident_id": str(incident.id) if incident else None,
    }
