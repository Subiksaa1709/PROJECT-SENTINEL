from datetime import datetime, timezone
import random
from typing import Any, Dict
from uuid import UUID
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.models import (
    Incident,
    IncidentTimeline,
    InfrastructureMetric,
    OperationalLog,
    RecoveryAction,
    RecoveryHistory,
    RecoveryVerification,
    Service,
    SystemEvent,
    User,
)
from app.schemas.recovery import RecoveryApprovalRequest, RecoveryRequestCreate
from app.services.monitoring_service import derive_service_status


def _snapshot_metrics(service: Service) -> Dict[str, Any]:
    return {
        "status": service.status,
        "cpu_usage": service.cpu_usage,
        "memory_usage": service.memory_usage,
        "network_traffic_mbps": service.network_traffic_mbps,
        "response_time_ms": service.response_time_ms,
        "availability_pct": service.availability_pct,
        "captured_at": datetime.now(timezone.utc).isoformat(),
    }


def request_recovery(
    db: Session,
    user: User,
    incident_id: UUID,
    payload: RecoveryRequestCreate,
) -> RecoveryAction:
    """Step 1: Request an approval-gated simulated recovery action."""
    incident = db.scalar(
        select(Incident).where(Incident.id == incident_id, Incident.user_id == user.id)
    )
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    if incident.status == "RESOLVED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Incident {incident.incident_code} is already RESOLVED.",
        )

    service = db.scalar(
        select(Service).where(Service.id == incident.service_id, Service.user_id == user.id)
    )
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Affected service not found.")

    active_req = db.scalar(
        select(RecoveryAction).where(
            RecoveryAction.user_id == user.id,
            RecoveryAction.incident_id == incident.id,
            RecoveryAction.execution_status.in_(("PENDING_APPROVAL", "APPROVED")),
        )
    )
    if active_req is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An active simulated recovery request ({active_req.action_code}) already exists with status {active_req.execution_status}.",
        )

    action_type = payload.action_type or incident.recommended_action or "RESTART_SERVICE"
    now = datetime.now(timezone.utc)
    before = _snapshot_metrics(service)

    action = RecoveryAction(
        user_id=user.id,
        incident_id=incident.id,
        service_id=service.id,
        action_code=f"REC-{str(uuid.uuid4())[:8].upper()}",
        action_type=action_type,
        title=f"[SIMULATED] {action_type.replace('_', ' ').title()} on {service.name}",
        description="Simulated recovery workflow only. Never executes real infrastructure or OS commands.",
        is_simulated=True,
        requires_approval=True,
        approval_status="PENDING_APPROVAL",
        execution_status="PENDING_APPROVAL",
        requested_by=user.email,
        approved_by=None,
        notes=payload.notes.strip(),
        result_summary="Awaiting explicit operator approval before simulated execution.",
        before_metrics=before,
        after_metrics={},
        created_at=now,
        updated_at=now,
    )
    db.add(action)
    db.flush()

    db.add(
        RecoveryHistory(
            user_id=user.id,
            recovery_action_id=action.id,
            incident_id=incident.id,
            service_id=service.id,
            event_stage="REQUESTED",
            actor=user.email,
            status_snapshot="PENDING_APPROVAL",
            summary=f"Requested simulated {action_type} for {incident.incident_code}.",
            before_metrics=before,
            after_metrics={},
            is_simulated=True,
            recorded_at=now,
        )
    )
    db.add(
        IncidentTimeline(
            user_id=user.id,
            incident_id=incident.id,
            event_type="RECOVERY_REQUESTED",
            actor=user.email,
            from_status=incident.status,
            to_status=incident.status,
            note=f"Submitted simulated recovery request {action.action_code} ({action_type}).",
            metadata_json={"recovery_action_id": str(action.id), "is_simulated": True},
            created_at=now,
        )
    )
    db.commit()
    db.refresh(action)
    return action


def approve_recovery(
    db: Session,
    user: User,
    recovery_id: UUID,
    payload: RecoveryApprovalRequest,
) -> RecoveryAction:
    """Step 2: Explicitly approve or reject a pending simulated recovery action."""
    action = db.scalar(
        select(RecoveryAction).where(RecoveryAction.id == recovery_id, RecoveryAction.user_id == user.id)
    )
    if action is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recovery action not found.")
    if action.approval_status != "PENDING_APPROVAL":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot approve/reject recovery {action.action_code}; current status is {action.approval_status}.",
        )

    now = datetime.now(timezone.utc)
    action.approved_by = user.email
    action.updated_at = now
    comment = payload.comment.strip()

    if payload.approved:
        action.approval_status = "APPROVED"
        action.execution_status = "APPROVED"
        action.result_summary = f"Approved by {user.email}. Ready for simulated execution." + (
            f" Note: {comment}" if comment else ""
        )
        stage = "APPROVED"
    else:
        action.approval_status = "REJECTED"
        action.execution_status = "REJECTED"
        action.result_summary = f"Rejected by {user.email}." + (f" Reason: {comment}" if comment else "")
        stage = "REJECTED"

    db.add(
        RecoveryHistory(
            user_id=user.id,
            recovery_action_id=action.id,
            incident_id=action.incident_id,
            service_id=action.service_id,
            event_stage=stage,
            actor=user.email,
            status_snapshot=action.execution_status,
            summary=action.result_summary,
            before_metrics=action.before_metrics,
            after_metrics=action.after_metrics,
            is_simulated=True,
            recorded_at=now,
        )
    )
    db.add(
        IncidentTimeline(
            user_id=user.id,
            incident_id=action.incident_id,
            event_type=f"RECOVERY_{stage}",
            actor=user.email,
            note=action.result_summary,
            metadata_json={"recovery_action_id": str(action.id), "is_simulated": True},
            created_at=now,
        )
    )
    db.commit()
    db.refresh(action)
    return action


def _apply_simulated_recovery(user: User, service: Service, action_type: str) -> None:
    """Mutates ONLY simulated DB telemetry records; never runs OS or real infrastructure commands."""
    now = datetime.now(timezone.utc)
    if action_type in ("RESTART_SERVICE", "RESTORE_SERVICE"):
        service.status = "HEALTHY"
        service.cpu_usage = float(random.randint(24, 42))
        service.memory_usage = float(random.randint(35, 52))
        service.network_traffic_mbps = float(random.randint(110, 210))
        service.response_time_ms = float(random.randint(90, 165))
        service.availability_pct = 99.98
        service.last_checked_at = now
        return

    if action_type == "REDUCE_LOAD":
        if service.status == "DOWN":
            service.last_checked_at = now
            return
        service.cpu_usage = round(max(26.0, service.cpu_usage * 0.45), 2)
        service.memory_usage = round(max(36.0, service.memory_usage * 0.55), 2)
        service.network_traffic_mbps = round(max(65.0, service.network_traffic_mbps * 0.48), 2)
        service.response_time_ms = round(max(95.0, service.response_time_ms * 0.25), 2)
        service.availability_pct = 99.95
        service.status = derive_service_status(
            user=user,
            current_status="HEALTHY",
            cpu_usage=service.cpu_usage,
            memory_usage=service.memory_usage,
            response_time_ms=service.response_time_ms,
        )
        service.last_checked_at = now


def execute_simulated_recovery(db: Session, user: User, recovery_id: UUID) -> RecoveryAction:
    """Step 3: Execute an explicitly approved simulated recovery action."""
    action = db.scalar(
        select(RecoveryAction).where(RecoveryAction.id == recovery_id, RecoveryAction.user_id == user.id)
    )
    if action is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recovery action not found.")
    if action.approval_status != "APPROVED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Recovery {action.action_code} cannot execute because approval_status is {action.approval_status}.",
        )
    if action.execution_status != "APPROVED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Recovery {action.action_code} already has execution_status={action.execution_status}.",
        )

    service = db.scalar(
        select(Service).where(Service.id == action.service_id, Service.user_id == user.id)
    )
    incident = db.scalar(
        select(Incident).where(Incident.id == action.incident_id, Incident.user_id == user.id)
    )
    if service is None or incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked service or incident not found.")

    now = datetime.now(timezone.utc)
    if not action.before_metrics:
        action.before_metrics = _snapshot_metrics(service)

    _apply_simulated_recovery(user, service, action.action_type)
    after = _snapshot_metrics(service)

    db.add(
        InfrastructureMetric(
            user_id=user.id,
            service_id=service.id,
            status=service.status,
            cpu_usage=service.cpu_usage,
            memory_usage=service.memory_usage,
            network_traffic_mbps=service.network_traffic_mbps,
            response_time_ms=service.response_time_ms,
            availability_pct=service.availability_pct,
            data_source=service.data_source,
            metadata_json={"simulated_recovery_id": str(action.id), "action_type": action.action_type},
            recorded_at=now,
        )
    )

    prev_inc_status = incident.status
    if incident.status != "RESOLVED":
        incident.status = "RECOVERING"
        incident.updated_at = now

    action.execution_status = "EXECUTED"
    action.executed_at = now
    action.updated_at = now
    action.after_metrics = after
    action.result_summary = (
        f"[SIMULATED] Executed {action.action_type} on {service.name}. "
        f"Run verification to confirm health before resolving {incident.incident_code}."
    )

    db.add(
        RecoveryHistory(
            user_id=user.id,
            recovery_action_id=action.id,
            incident_id=incident.id,
            service_id=service.id,
            event_stage="SIMULATED_EXECUTION",
            actor=user.email,
            status_snapshot="EXECUTED",
            summary=action.result_summary,
            before_metrics=action.before_metrics,
            after_metrics=after,
            is_simulated=True,
            recorded_at=now,
        )
    )
    db.add(
        IncidentTimeline(
            user_id=user.id,
            incident_id=incident.id,
            event_type="SIMULATED_RECOVERY_EXECUTED",
            actor=user.email,
            from_status=prev_inc_status,
            to_status=incident.status,
            note=action.result_summary,
            metadata_json={"recovery_action_id": str(action.id), "is_simulated": True},
            created_at=now,
        )
    )
    db.add(
        OperationalLog(
            user_id=user.id,
            service_id=service.id,
            level="INFO",
            source=service.service_key,
            message=f"[SIMULATED RECOVERY] {action.action_type} executed on {service.name}; awaiting verification.",
            context_json={"action_code": action.action_code},
            data_source=service.data_source,
            logged_at=now,
        )
    )
    db.commit()
    db.refresh(action)
    return action


def verify_recovery(db: Session, user: User, recovery_id: UUID) -> RecoveryVerification:
    """Step 4: Verify post-recovery metrics and transition incident only when verified."""
    action = db.scalar(
        select(RecoveryAction).where(RecoveryAction.id == recovery_id, RecoveryAction.user_id == user.id)
    )
    if action is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recovery action not found.")
    if action.execution_status not in ("EXECUTED", "FAILED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Recovery {action.action_code} cannot be verified while execution_status is {action.execution_status}.",
        )

    service = db.scalar(
        select(Service).where(Service.id == action.service_id, Service.user_id == user.id)
    )
    incident = db.scalar(
        select(Incident).where(Incident.id == action.incident_id, Incident.user_id == user.id)
    )
    if service is None or incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Linked service or incident not found.")

    settings = get_settings()
    prefs = user.preferences_json or {}
    cpu_warn = float(prefs.get("cpu_warning_threshold", settings.cpu_warning_threshold))
    cpu_high = round((cpu_warn + float(prefs.get("cpu_critical_threshold", settings.cpu_critical_threshold))) / 2, 1)
    mem_warn = float(prefs.get("memory_warning_threshold", settings.memory_warning_threshold))
    mem_high = round((mem_warn + float(prefs.get("memory_critical_threshold", settings.memory_critical_threshold))) / 2, 1)
    resp_warn = float(prefs.get("response_warning_threshold", settings.response_warning_threshold))
    resp_high = round((resp_warn + float(prefs.get("response_critical_threshold", settings.response_critical_threshold))) / 2, 1)

    checks = {
        "service_status": service.status,
        "response_time_ms": {
            "observed": service.response_time_ms,
            "threshold": resp_warn,
            "passed": service.status != "DOWN" and service.response_time_ms < resp_warn,
        },
        "cpu_usage": {
            "observed": service.cpu_usage,
            "threshold": cpu_warn,
            "passed": service.status != "DOWN" and service.cpu_usage < cpu_warn,
        },
        "memory_usage": {
            "observed": service.memory_usage,
            "threshold": mem_warn,
            "passed": service.status != "DOWN" and service.memory_usage < mem_warn,
        },
    }

    if (
        service.status in ("DOWN", "CRITICAL")
        or service.cpu_usage >= cpu_high
        or service.memory_usage >= mem_high
        or service.response_time_ms >= resp_high
    ):
        outcome = "RECOVERY_FAILED"
        summary = f"[SIMULATED VERIFICATION] Service {service.name} remains unhealthy ({service.status})."
    elif (
        service.status == "WARNING"
        or not checks["response_time_ms"]["passed"]
        or not checks["cpu_usage"]["passed"]
        or not checks["memory_usage"]["passed"]
    ):
        outcome = "RECOVERY_PARTIAL"
        summary = f"[SIMULATED VERIFICATION] Service {service.name} partially recovered ({service.status}), some thresholds still elevated."
    else:
        outcome = "RECOVERY_SUCCESSFUL"
        summary = f"[SIMULATED VERIFICATION] Service {service.name} verified HEALTHY across CPU, memory, and latency."

    now = datetime.now(timezone.utc)
    after = _snapshot_metrics(service)

    verification = RecoveryVerification(
        user_id=user.id,
        recovery_action_id=action.id,
        incident_id=incident.id,
        service_id=service.id,
        outcome=outcome,
        service_status=service.status,
        checks_json=checks,
        before_metrics=action.before_metrics,
        after_metrics=after,
        summary=summary,
        is_simulated=True,
        verified_at=now,
    )
    db.add(verification)

    action.after_metrics = after
    action.updated_at = now
    action.result_summary = summary
    if outcome == "RECOVERY_FAILED":
        action.execution_status = "FAILED"

    prev_inc_status = incident.status
    incident.verification_outcome = outcome
    incident.updated_at = now
    if outcome == "RECOVERY_SUCCESSFUL":
        incident.status = "RESOLVED"
        incident.resolved_at = now
    elif outcome == "RECOVERY_PARTIAL":
        incident.status = "INVESTIGATING"
    else:
        incident.status = "FAILED"

    db.add(
        RecoveryHistory(
            user_id=user.id,
            recovery_action_id=action.id,
            incident_id=incident.id,
            service_id=service.id,
            event_stage="VERIFIED",
            actor=user.email,
            status_snapshot=outcome,
            summary=summary,
            before_metrics=action.before_metrics,
            after_metrics=after,
            is_simulated=True,
            recorded_at=now,
        )
    )
    db.add(
        IncidentTimeline(
            user_id=user.id,
            incident_id=incident.id,
            event_type="RECOVERY_VERIFIED",
            actor=user.email,
            from_status=prev_inc_status,
            to_status=incident.status,
            note=summary,
            metadata_json={"outcome": outcome, "is_simulated": True},
            created_at=now,
        )
    )
    db.add(
        SystemEvent(
            user_id=user.id,
            service_id=service.id,
            event_type="RECOVERY_VERIFIED",
            severity="INFO" if outcome == "RECOVERY_SUCCESSFUL" else "WARNING",
            title=f"{action.action_code}: {outcome}",
            details=summary,
            payload_json={"outcome": outcome, "incident_code": incident.incident_code},
            data_source=service.data_source,
            occurred_at=now,
        )
    )
    db.commit()
    db.refresh(verification)
    return verification
