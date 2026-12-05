from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database.models import Anomaly, Service, User
from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.anomaly import AnomalyOut
from app.schemas.common import APIResponse

router = APIRouter(prefix="/api/anomalies", tags=["Anomalies"])


@router.get("", response_model=APIResponse[List[AnomalyOut]])
def list_anomalies(
    service_id: Optional[UUID] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    acknowledged: Optional[bool] = Query(default=None),
    q: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Anomaly).where(Anomaly.user_id == current_user.id)
    if service_id:
        stmt = stmt.where(Anomaly.service_id == service_id)
    if severity:
        stmt = stmt.where(Anomaly.severity == severity.upper())
    if acknowledged is not None:
        stmt = stmt.where(Anomaly.is_acknowledged.is_(acknowledged))

    rows = db.scalars(stmt.order_by(desc(Anomaly.detected_at)).limit(200)).all()
    services = db.scalars(select(Service).where(Service.user_id == current_user.id)).all()
    svc_names = {s.id: s.name for s in services}

    if q:
        needle = q.strip().lower()
        rows = [
            r
            for r in rows
            if needle in r.metric_name.lower()
            or needle in r.explanation.lower()
            or needle in svc_names.get(r.service_id, "").lower()
        ]

    output = []
    for row in rows:
        item = AnomalyOut.model_validate(row)
        item.service_name = svc_names.get(row.service_id)
        output.append(item)

    return APIResponse(message="Anomalies retrieved.", data=output)


@router.patch("/{anomaly_id}/acknowledge", response_model=APIResponse[AnomalyOut])
def acknowledge_anomaly(
    anomaly_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ano = db.scalar(
        select(Anomaly).where(Anomaly.id == anomaly_id, Anomaly.user_id == current_user.id)
    )
    if ano is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Anomaly not found.")

    ano.is_acknowledged = True
    db.commit()
    db.refresh(ano)
    svc = db.scalar(select(Service).where(Service.id == ano.service_id))
    out = AnomalyOut.model_validate(ano)
    out.service_name = svc.name if svc else None
    return APIResponse(message="Anomaly acknowledged.", data=out)
