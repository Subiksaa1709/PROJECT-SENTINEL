from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database.models import (
    Incident,
    RecoveryAction,
    RecoveryHistory,
    RecoveryVerification,
    Service,
    User,
)
from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.common import APIResponse
from app.schemas.recovery import (
    RecoveryActionOut,
    RecoveryApprovalRequest,
    RecoveryHistoryOut,
    RecoveryRequestCreate,
    RecoveryVerificationOut,
)
from app.services.recovery_service import (
    approve_recovery,
    execute_simulated_recovery,
    request_recovery,
    verify_recovery,
)

router = APIRouter(prefix="/api/recovery", tags=["Simulated Recovery"])


@router.get("/actions", response_model=APIResponse[List[RecoveryActionOut]])
def list_recovery_actions(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    incident_id: Optional[UUID] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(RecoveryAction).where(RecoveryAction.user_id == current_user.id)
    if status_filter:
        stmt = stmt.where(RecoveryAction.execution_status == status_filter.upper())
    if incident_id:
        stmt = stmt.where(RecoveryAction.incident_id == incident_id)

    rows = db.scalars(stmt.order_by(desc(RecoveryAction.created_at)).limit(150)).all()
    svc_map = {
        s.id: s.name
        for s in db.scalars(select(Service).where(Service.user_id == current_user.id)).all()
    }
    inc_map = {
        i.id: i.incident_code
        for i in db.scalars(select(Incident).where(Incident.user_id == current_user.id)).all()
    }

    output: List[RecoveryActionOut] = []
    for row in rows:
        item = RecoveryActionOut.model_validate(row)
        item.service_name = svc_map.get(row.service_id)
        item.incident_code = inc_map.get(row.incident_id)
        output.append(item)
    return APIResponse(message="Simulated recovery actions retrieved.", data=output)


@router.get("/history", response_model=APIResponse[List[RecoveryHistoryOut]])
def list_recovery_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(RecoveryHistory)
        .where(RecoveryHistory.user_id == current_user.id)
        .order_by(desc(RecoveryHistory.recorded_at))
        .limit(200)
    ).all()
    return APIResponse(
        message="Simulated recovery history retrieved.",
        data=[RecoveryHistoryOut.model_validate(r) for r in rows],
    )


@router.get("/verifications", response_model=APIResponse[List[RecoveryVerificationOut]])
def list_verifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(RecoveryVerification)
        .where(RecoveryVerification.user_id == current_user.id)
        .order_by(desc(RecoveryVerification.verified_at))
        .limit(150)
    ).all()
    svc_map = {
        s.id: s.name
        for s in db.scalars(select(Service).where(Service.user_id == current_user.id)).all()
    }
    output: List[RecoveryVerificationOut] = []
    for row in rows:
        item = RecoveryVerificationOut.model_validate(row)
        item.service_name = svc_map.get(row.service_id)
        output.append(item)
    return APIResponse(message="Recovery verifications retrieved.", data=output)


@router.post("/{incident_id}/request", response_model=APIResponse[RecoveryActionOut], status_code=201)
def create_recovery_request(
    incident_id: UUID,
    payload: RecoveryRequestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    action = request_recovery(db, current_user, incident_id, payload)
    svc = db.scalar(select(Service).where(Service.id == action.service_id))
    inc = db.scalar(select(Incident).where(Incident.id == action.incident_id))
    out = RecoveryActionOut.model_validate(action)
    out.service_name = svc.name if svc else None
    out.incident_code = inc.incident_code if inc else None
    return APIResponse(message="Simulated recovery request submitted for approval.", data=out)


@router.post("/{recovery_id}/approve", response_model=APIResponse[RecoveryActionOut])
def process_recovery_approval(
    recovery_id: UUID,
    payload: RecoveryApprovalRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    action = approve_recovery(db, current_user, recovery_id, payload)
    svc = db.scalar(select(Service).where(Service.id == action.service_id))
    inc = db.scalar(select(Incident).where(Incident.id == action.incident_id))
    out = RecoveryActionOut.model_validate(action)
    out.service_name = svc.name if svc else None
    out.incident_code = inc.incident_code if inc else None
    return APIResponse(message="Recovery approval decision recorded.", data=out)


@router.post("/{recovery_id}/execute", response_model=APIResponse[RecoveryActionOut])
def run_simulated_recovery(
    recovery_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    action = execute_simulated_recovery(db, current_user, recovery_id)
    svc = db.scalar(select(Service).where(Service.id == action.service_id))
    inc = db.scalar(select(Incident).where(Incident.id == action.incident_id))
    out = RecoveryActionOut.model_validate(action)
    out.service_name = svc.name if svc else None
    out.incident_code = inc.incident_code if inc else None
    return APIResponse(
        message="Simulated recovery executed. Run verification to evaluate post-recovery health.",
        data=out,
    )


@router.post("/{recovery_id}/verify", response_model=APIResponse[RecoveryVerificationOut])
def run_recovery_verification(
    recovery_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verification = verify_recovery(db, current_user, recovery_id)
    svc = db.scalar(select(Service).where(Service.id == verification.service_id))
    out = RecoveryVerificationOut.model_validate(verification)
    out.service_name = svc.name if svc else None
    return APIResponse(message="Recovery verification completed.", data=out)
