from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database.models import Incident, RootCauseAnalysis, Service, User
from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.common import APIResponse
from app.schemas.incident import RootCauseOut

router = APIRouter(prefix="/api/root-cause", tags=["Root Cause Analysis"])


@router.get("", response_model=APIResponse[List[RootCauseOut]])
def list_root_causes(
    service_id: Optional[UUID] = Query(default=None),
    confidence_level: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(RootCauseAnalysis).where(RootCauseAnalysis.user_id == current_user.id)
    if service_id:
        stmt = stmt.where(RootCauseAnalysis.service_id == service_id)
    if confidence_level:
        stmt = stmt.where(RootCauseAnalysis.confidence_level == confidence_level.upper())

    rows = db.scalars(stmt.order_by(desc(RootCauseAnalysis.updated_at)).limit(150)).all()
    services = db.scalars(select(Service).where(Service.user_id == current_user.id)).all()
    incidents = db.scalars(select(Incident).where(Incident.user_id == current_user.id)).all()
    svc_map = {s.id: s.name for s in services}
    inc_map = {i.id: i.incident_code for i in incidents}

    if q:
        needle = q.strip().lower()
        rows = [
            r
            for r in rows
            if needle in r.detected_issue.lower()
            or needle in r.probable_root_cause.lower()
            or needle in svc_map.get(r.service_id, "").lower()
            or needle in inc_map.get(r.incident_id, "").lower()
        ]

    output: List[RootCauseOut] = []
    for row in rows:
        item = RootCauseOut.model_validate(row)
        item.service_name = svc_map.get(row.service_id)
        item.incident_code = inc_map.get(row.incident_id)
        output.append(item)
    return APIResponse(message="Root cause analyses retrieved.", data=output)


@router.patch("/{rca_id}/confirm", response_model=APIResponse[RootCauseOut])
def confirm_root_cause(
    rca_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rca = db.scalar(
        select(RootCauseAnalysis).where(
            RootCauseAnalysis.id == rca_id, RootCauseAnalysis.user_id == current_user.id
        )
    )
    if rca is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Root cause analysis not found.")

    if not rca.supporting_evidence:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot confirm root cause without supporting telemetry or anomaly evidence.",
        )

    rca.is_confirmed = True
    rca.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(rca)

    svc = db.scalar(select(Service).where(Service.id == rca.service_id))
    inc = db.scalar(select(Incident).where(Incident.id == rca.incident_id))
    out = RootCauseOut.model_validate(rca)
    out.service_name = svc.name if svc else None
    out.incident_code = inc.incident_code if inc else None
    return APIResponse(message="Root cause confirmed with supporting evidence.", data=out)
