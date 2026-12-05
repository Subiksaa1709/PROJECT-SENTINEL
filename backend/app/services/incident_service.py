from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database.models import (
    Anomaly,
    Incident,
    IncidentTimeline,
    RootCauseAnalysis,
    Service,
    SystemEvent,
    User,
)
from app.schemas.incident import IncidentCreateRequest

ACTIVE_INCIDENT_STATUSES = ("OPEN", "INVESTIGATING", "RECOVERING")

SEVERITY_RANK = {
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
    "CRITICAL": 4,
}

INCIDENT_TRANSITIONS = {
    "OPEN": ["INVESTIGATING", "RECOVERING", "FAILED"],
    "INVESTIGATING": ["RECOVERING", "FAILED"],
    "RECOVERING": ["RESOLVED", "INVESTIGATING", "FAILED"],
    "FAILED": ["INVESTIGATING", "RECOVERING"],
    "RESOLVED": [],
}

ROOT_CAUSE_RULES = {
    "serviceAvailability": {
        "detected_issue": "Service Unavailability",
        "probable_root_cause": "Process unavailability or unscheduled termination preventing service health responses.",
        "recommended_action": "RESTART_SERVICE",
    },
    "cpu_usage": {
        "detected_issue": "Excessive CPU Utilization",
        "probable_root_cause": "Compute saturation or unthrottled concurrent worker execution.",
        "recommended_action": "REDUCE_LOAD",
    },
    "memory_usage": {
        "detected_issue": "High Memory Utilization",
        "probable_root_cause": "Elevated heap/buffer retention or uncollected memory allocation pressure.",
        "recommended_action": "REDUCE_LOAD",
    },
    "response_time_ms": {
        "detected_issue": "Elevated Response Latency",
        "probable_root_cause": "Application request queue backlog or downstream dependency latency.",
        "recommended_action": "REDUCE_LOAD",
    },
    "network_traffic_mbps": {
        "detected_issue": "Abnormal Network Throughput Spike",
        "probable_root_cause": "Ingress/egress traffic surge or upstream retry storm.",
        "recommended_action": "REDUCE_LOAD",
    },
}


def build_rule_rca_payload(service: Service, anomalies: List[Anomaly]) -> Optional[Dict[str, Any]]:
    if not anomalies:
        return None

    primary = max(anomalies, key=lambda a: SEVERITY_RANK.get(a.severity, 0))
    rule = ROOT_CAUSE_RULES.get(
        primary.metric_name,
        {
            "detected_issue": "Abnormal Operational Metric",
            "probable_root_cause": "Observed metric deviated outside configured operating bounds.",
            "recommended_action": "RESTART_SERVICE",
        },
    )

    recommended_action = rule["recommended_action"]
    if primary.severity == "CRITICAL" and primary.metric_name != "serviceAvailability":
        recommended_action = "RESTART_SERVICE"

    if primary.severity == "CRITICAL" or len(anomalies) >= 2:
        confidence_level = "HIGH"
        rationale = (
            f"Supported by {len(anomalies)} observed metric anomaly/anomalies "
            f"with primary severity {primary.severity}."
        )
    elif primary.severity in ("HIGH", "MEDIUM"):
        confidence_level = "MEDIUM"
        rationale = f"Supported by direct threshold breach ({primary.severity}) on {service.name}."
    else:
        confidence_level = "LOW"
        rationale = "Based on an early statistical deviation against rolling baseline."

    secondary_causes = [
        ROOT_CAUSE_RULES[a.metric_name]["probable_root_cause"]
        for a in anomalies
        if a.id != primary.id and a.metric_name in ROOT_CAUSE_RULES
    ]
    combined_cause = rule["probable_root_cause"]
    if secondary_causes:
        combined_cause = f"{combined_cause} Contributing factor(s): {' '.join(secondary_causes)}"

    supporting_evidence = [
        {
            "anomaly_id": str(a.id),
            "metric_name": a.metric_name,
            "observed_value": a.observed_value,
            "expected_threshold": a.expected_threshold,
            "severity": a.severity,
            "detected_at": a.detected_at.isoformat(),
            "explanation": a.explanation,
        }
        for a in anomalies
    ]

    return {
        "detected_issue": rule["detected_issue"],
        "probable_root_cause": combined_cause,
        "confidence_level": confidence_level,
        "confidence_rationale": rationale,
        "recommended_action": recommended_action,
        "supporting_evidence": supporting_evidence,
        "severity": primary.severity,
        "primary_issue_key": primary.issue_key,
    }


def upsert_incident_from_anomalies(
    db: Session,
    user: User,
    service: Service,
    anomalies: List[Anomaly],
) -> tuple[Optional[Incident], bool]:
    """Create or deduplicate an active incident and record evidence + RCA + timeline."""
    rca_data = build_rule_rca_payload(service, anomalies)
    if rca_data is None:
        return None, False

    now = datetime.now(timezone.utc)
    detected_keys = {a.issue_key for a in anomalies}

    active_candidates = db.scalars(
        select(Incident).where(
            Incident.user_id == user.id,
            Incident.service_id == service.id,
            Incident.status.in_(ACTIVE_INCIDENT_STATUSES),
        )
    ).all()

    existing_active = next(
        (
            inc
            for inc in active_candidates
            if inc.issue_key in detected_keys or inc.issue_key == rca_data["primary_issue_key"]
        ),
        None,
    )

    if existing_active is not None:
        existing_active.updated_at = now
        existing_active.severity = rca_data["severity"]
        existing_active.recommended_action = rca_data["recommended_action"]
        existing_active.confidence_level = rca_data["confidence_level"]
        existing_active.occurrence_count += 1

        existing_rca = db.scalar(
            select(RootCauseAnalysis)
            .where(RootCauseAnalysis.incident_id == existing_active.id)
            .order_by(RootCauseAnalysis.updated_at.desc())
        )
        if existing_rca is not None:
            existing_rca.probable_root_cause = rca_data["probable_root_cause"]
            existing_rca.confidence_level = rca_data["confidence_level"]
            existing_rca.confidence_rationale = rca_data["confidence_rationale"]
            existing_rca.recommended_action = rca_data["recommended_action"]
            existing_rca.supporting_evidence = rca_data["supporting_evidence"]
            existing_rca.updated_at = now

        db.add(
            IncidentTimeline(
                user_id=user.id,
                incident_id=existing_active.id,
                event_type="EVIDENCE_UPDATED",
                actor="sentinel-monitoring-engine",
                from_status=existing_active.status,
                to_status=existing_active.status,
                note=(
                    f"Recurrent anomaly observed (#{existing_active.occurrence_count}). "
                    f"Updated supporting evidence without duplicating active incident."
                ),
                metadata_json={"anomaly_count": len(anomalies)},
                created_at=now,
            )
        )
        db.flush()
        return existing_active, True

    incident_code = f"INC-{str(uuid.uuid4())[:8].upper()}"
    description = " ".join(item["explanation"] for item in rca_data["supporting_evidence"])
    incident = Incident(
        user_id=user.id,
        service_id=service.id,
        incident_code=incident_code,
        title=f"{rca_data['detected_issue']} on {service.name}",
        description=description,
        issue_key=rca_data["primary_issue_key"],
        severity=rca_data["severity"],
        status="OPEN",
        recommended_action=rca_data["recommended_action"],
        confidence_level=rca_data["confidence_level"],
        occurrence_count=1,
        verification_outcome=None,
        data_source=service.data_source,
        created_at=now,
        updated_at=now,
    )
    db.add(incident)
    db.flush()

    db.add(
        RootCauseAnalysis(
            user_id=user.id,
            incident_id=incident.id,
            service_id=service.id,
            detected_issue=rca_data["detected_issue"],
            probable_root_cause=rca_data["probable_root_cause"],
            is_confirmed=False,  # Hypothesis requires operator/evidence confirmation
            confidence_level=rca_data["confidence_level"],
            confidence_rationale=rca_data["confidence_rationale"],
            recommended_action=rca_data["recommended_action"],
            supporting_evidence=rca_data["supporting_evidence"],
            analysis_source="RULE_ENGINE",
            created_at=now,
            updated_at=now,
        )
    )

    db.add(
        IncidentTimeline(
            user_id=user.id,
            incident_id=incident.id,
            event_type="INCIDENT_OPENED",
            actor="sentinel-monitoring-engine",
            from_status=None,
            to_status="OPEN",
            note=f"Automated incident created from {len(anomalies)} detected anomaly/anomalies.",
            metadata_json={"issue_key": incident.issue_key, "data_source": service.data_source},
            created_at=now,
        )
    )

    db.add(
        SystemEvent(
            user_id=user.id,
            service_id=service.id,
            event_type="INCIDENT_CREATED",
            severity=incident.severity,
            title=f"{incident.incident_code}: {incident.title}",
            details=incident.description,
            payload_json={"incident_id": str(incident.id), "incident_code": incident.incident_code},
            data_source=service.data_source,
            occurred_at=now,
        )
    )
    db.flush()
    return incident, False


def create_manual_incident(db: Session, user: User, payload: IncidentCreateRequest) -> Incident:
    service = db.scalar(
        select(Service).where(Service.id == payload.service_id, Service.user_id == user.id)
    )
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target service not found in your workspace.",
        )

    normalized_title = payload.title.strip().lower()
    active_same = db.scalars(
        select(Incident).where(
            Incident.user_id == user.id,
            Incident.service_id == service.id,
            Incident.status.in_(ACTIVE_INCIDENT_STATUSES),
        )
    ).all()
    duplicate = next((i for i in active_same if i.title.strip().lower() == normalized_title), None)
    if duplicate is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An active incident ({duplicate.incident_code}) already exists for this service and title.",
        )

    now = datetime.now(timezone.utc)
    incident = Incident(
        user_id=user.id,
        service_id=service.id,
        incident_code=f"INC-{str(uuid.uuid4())[:8].upper()}",
        title=payload.title.strip(),
        description=payload.description.strip(),
        issue_key=f"{service.service_key}:manual",
        severity=payload.severity,
        status="OPEN",
        recommended_action=payload.recommended_action,
        confidence_level="MEDIUM",
        occurrence_count=1,
        data_source=service.data_source,
        created_at=now,
        updated_at=now,
    )
    db.add(incident)
    db.flush()

    db.add(
        RootCauseAnalysis(
            user_id=user.id,
            incident_id=incident.id,
            service_id=service.id,
            detected_issue=payload.title.strip(),
            probable_root_cause=(
                payload.probable_root_cause.strip()
                if payload.probable_root_cause
                else "Manual operator-reported incident. Investigation and evidence collection in progress."
            ),
            is_confirmed=False,
            confidence_level="LOW" if not payload.probable_root_cause else "MEDIUM",
            confidence_rationale="Operator-submitted hypothesis; awaiting metric/log corroboration.",
            recommended_action=payload.recommended_action,
            supporting_evidence=[],
            analysis_source="OPERATOR_INPUT",
            created_at=now,
            updated_at=now,
        )
    )

    db.add(
        IncidentTimeline(
            user_id=user.id,
            incident_id=incident.id,
            event_type="INCIDENT_OPENED",
            actor=user.email,
            from_status=None,
            to_status="OPEN",
            note="Manual incident opened by operator.",
            metadata_json={},
            created_at=now,
        )
    )
    db.commit()
    db.refresh(incident)
    return incident


def update_incident_status(
    db: Session,
    user: User,
    incident_id: uuid.UUID,
    next_status: str,
    note: str = "",
) -> Incident:
    incident = db.scalar(
        select(Incident).where(Incident.id == incident_id, Incident.user_id == user.id)
    )
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")

    if next_status == incident.status:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Incident is already in status {incident.status}.",
        )

    allowed = INCIDENT_TRANSITIONS.get(incident.status, [])
    if next_status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status transition from {incident.status} to {next_status}. Allowed: {', '.join(allowed) or 'none'}.",
        )

    if next_status == "RESOLVED" and incident.verification_outcome != "RECOVERY_SUCCESSFUL":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot mark an incident RESOLVED without a RECOVERY_SUCCESSFUL verification.",
        )

    now = datetime.now(timezone.utc)
    prev_status = incident.status
    incident.status = next_status
    incident.updated_at = now
    if next_status == "RESOLVED":
        incident.resolved_at = now

    db.add(
        IncidentTimeline(
            user_id=user.id,
            incident_id=incident.id,
            event_type="STATUS_CHANGED",
            actor=user.email,
            from_status=prev_status,
            to_status=next_status,
            note=note.strip() or f"Status transitioned from {prev_status} to {next_status}.",
            metadata_json={},
            created_at=now,
        )
    )
    db.commit()
    db.refresh(incident)
    return incident


def add_incident_note(
    db: Session,
    user: User,
    incident_id: uuid.UUID,
    note: str,
) -> IncidentTimeline:
    incident = db.scalar(
        select(Incident).where(Incident.id == incident_id, Incident.user_id == user.id)
    )
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")

    entry = IncidentTimeline(
        user_id=user.id,
        incident_id=incident.id,
        event_type="INVESTIGATION_NOTE",
        actor=user.email,
        from_status=incident.status,
        to_status=incident.status,
        note=note.strip(),
        metadata_json={},
        created_at=datetime.now(timezone.utc),
    )
    db.add(entry)
    incident.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(entry)
    return entry


def get_incident_detail(db: Session, user: User, incident_id: uuid.UUID) -> Incident:
    incident = db.scalar(
        select(Incident)
        .options(
            selectinload(Incident.timeline),
            selectinload(Incident.root_causes),
            selectinload(Incident.service),
        )
        .where(Incident.id == incident_id, Incident.user_id == user.id)
    )
    if incident is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    return incident
