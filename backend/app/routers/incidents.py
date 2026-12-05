from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database.models import Incident, Service, User
from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.common import APIResponse
from app.schemas.incident import (
    IncidentCreateRequest,
    IncidentDetailOut,
    IncidentNoteRequest,
    IncidentOut,
    IncidentStatusUpdateRequest,
    IncidentTimelineOut,
    RootCauseOut,
)
from app.services.incident_service import (
    add_incident_note,
    create_manual_incident,
    get_incident_detail,
    update_incident_status,
)

router = APIRouter(prefix="/api/incidents", tags=["Incidents"])


@router.get("", response_model=APIResponse[List[IncidentOut]])
def list_incidents(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    severity: Optional[str] = Query(default=None),
    service_id: Optional[UUID] = Query(default=None),
    history_only: bool = Query(default=False),
    q: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Incident).where(Incident.user_id == current_user.id)
    if status_filter:
        stmt = stmt.where(Incident.status == status_filter.upper())
    elif history_only:
        stmt = stmt.where(Incident.status.in_(("RESOLVED", "FAILED")))
    if severity:
        stmt = stmt.where(Incident.severity == severity.upper())
    if service_id:
        stmt = stmt.where(Incident.service_id == service_id)

    rows = db.scalars(stmt.order_by(desc(Incident.created_at))).all()
    services = db.scalars(select(Service).where(Service.user_id == current_user.id)).all()
    svc_names = {s.id: s.name for s in services}

    if q:
        needle = q.strip().lower()
        rows = [
            r
            for r in rows
            if needle in r.title.lower()
            or needle in r.incident_code.lower()
            or needle in r.description.lower()
            or needle in svc_names.get(r.service_id, "").lower()
        ]

    output: List[IncidentOut] = []
    for row in rows:
        item = IncidentOut.model_validate(row)
        item.service_name = svc_names.get(row.service_id)
        output.append(item)
    return APIResponse(message="Incidents retrieved.", data=output)


@router.post("", response_model=APIResponse[IncidentOut], status_code=201)
def create_incident(
    payload: IncidentCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inc = create_manual_incident(db, current_user, payload)
    svc = db.scalar(select(Service).where(Service.id == inc.service_id))
    out = IncidentOut.model_validate(inc)
    out.service_name = svc.name if svc else None
    return APIResponse(message="Incident created.", data=out)


@router.get("/{incident_id}", response_model=APIResponse[IncidentDetailOut])
def get_incident(
    incident_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inc = get_incident_detail(db, current_user, incident_id)
    out = IncidentDetailOut(
        id=inc.id,
        user_id=inc.user_id,
        service_id=inc.service_id,
        service_name=inc.service.name if inc.service else None,
        incident_code=inc.incident_code,
        title=inc.title,
        description=inc.description,
        issue_key=inc.issue_key,
        severity=inc.severity,
        status=inc.status,
        recommended_action=inc.recommended_action,
        confidence_level=inc.confidence_level,
        occurrence_count=inc.occurrence_count,
        verification_outcome=inc.verification_outcome,
        data_source=inc.data_source,
        created_at=inc.created_at,
        updated_at=inc.updated_at,
        resolved_at=inc.resolved_at,
        timeline=[IncidentTimelineOut.model_validate(t) for t in inc.timeline],
        root_causes=[
            RootCauseOut(
                id=r.id,
                incident_id=r.incident_id,
                service_id=r.service_id,
                service_name=inc.service.name if inc.service else None,
                incident_code=inc.incident_code,
                detected_issue=r.detected_issue,
                probable_root_cause=r.probable_root_cause,
                is_confirmed=r.is_confirmed,
                confidence_level=r.confidence_level,
                confidence_rationale=r.confidence_rationale,
                recommended_action=r.recommended_action,
                supporting_evidence=r.supporting_evidence,
                analysis_source=r.analysis_source,
                created_at=r.created_at,
                updated_at=r.updated_at,
            )
            for r in inc.root_causes
        ],
    )
    return APIResponse(message="Incident detail retrieved.", data=out)


@router.patch("/{incident_id}/status", response_model=APIResponse[IncidentOut])
def patch_incident_status(
    incident_id: UUID,
    payload: IncidentStatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inc = update_incident_status(db, current_user, incident_id, payload.status, payload.note)
    svc = db.scalar(select(Service).where(Service.id == inc.service_id))
    out = IncidentOut.model_validate(inc)
    out.service_name = svc.name if svc else None
    return APIResponse(message="Incident status updated.", data=out)


@router.post("/{incident_id}/notes", response_model=APIResponse[IncidentTimelineOut], status_code=201)
def post_incident_note(
    incident_id: UUID,
    payload: IncidentNoteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    entry = add_incident_note(db, current_user, incident_id, payload.note)
    return APIResponse(message="Timeline note added.", data=IncidentTimelineOut.model_validate(entry))
