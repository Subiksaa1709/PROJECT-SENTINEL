from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Service, SystemEvent, User
from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.common import APIResponse
from app.schemas.service import ServiceCreateRequest, ServiceOut, ServiceUpdateRequest

router = APIRouter(prefix="/api/services", tags=["Services"])


@router.get("", response_model=APIResponse[List[ServiceOut]])
def list_services(
    q: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    data_source: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Service).where(Service.user_id == current_user.id)
    if status_filter:
        stmt = stmt.where(Service.status == status_filter.upper())
    if data_source:
        stmt = stmt.where(Service.data_source == data_source.upper())
    services = db.scalars(stmt.order_by(Service.created_at.asc())).all()

    if q:
        needle = q.strip().lower()
        services = [
            s
            for s in services
            if needle in s.name.lower() or needle in s.service_key.lower() or needle in s.description.lower()
        ]

    return APIResponse(
        message="Services retrieved.",
        data=[ServiceOut.model_validate(s) for s in services],
    )


@router.post("", response_model=APIResponse[ServiceOut], status_code=201)
def create_service(
    payload: ServiceCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = db.scalar(
        select(Service).where(
            Service.user_id == current_user.id,
            Service.service_key == payload.service_key,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Service key '{payload.service_key}' already exists in your workspace.",
        )

    now = datetime.now(timezone.utc)
    service = Service(
        user_id=current_user.id,
        service_key=payload.service_key,
        name=payload.name.strip(),
        description=payload.description.strip(),
        environment=payload.environment.strip(),
        endpoint_url=payload.endpoint_url,
        tier=payload.tier.strip(),
        dependencies_json=payload.dependencies_json,
        status="HEALTHY",
        cpu_usage=22.0,
        memory_usage=35.0,
        network_traffic_mbps=95.0,
        response_time_ms=105.0,
        availability_pct=100.0,
        data_source=payload.data_source,
        is_active=True,
        last_checked_at=now,
    )
    db.add(service)
    db.flush()

    db.add(
        SystemEvent(
            user_id=current_user.id,
            service_id=service.id,
            event_type="SERVICE_REGISTERED",
            severity="INFO",
            title=f"Registered service {service.name}",
            details=f"Service key {service.service_key} added ({service.data_source}).",
            payload_json={"service_key": service.service_key, "data_source": service.data_source},
            data_source=service.data_source,
            occurred_at=now,
        )
    )
    db.commit()
    db.refresh(service)
    return APIResponse(message="Service created.", data=ServiceOut.model_validate(service))


@router.get("/{service_id}", response_model=APIResponse[ServiceOut])
def get_service(
    service_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = db.scalar(
        select(Service).where(Service.id == service_id, Service.user_id == current_user.id)
    )
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found.")
    return APIResponse(message="Service retrieved.", data=ServiceOut.model_validate(service))


@router.patch("/{service_id}", response_model=APIResponse[ServiceOut])
def update_service(
    service_id: UUID,
    payload: ServiceUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = db.scalar(
        select(Service).where(Service.id == service_id, Service.user_id == current_user.id)
    )
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(service, field, value)
    service.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(service)
    return APIResponse(message="Service updated.", data=ServiceOut.model_validate(service))


@router.delete("/{service_id}", response_model=APIResponse[dict])
def delete_service(
    service_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service = db.scalar(
        select(Service).where(Service.id == service_id, Service.user_id == current_user.id)
    )
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found.")
    db.delete(service)
    db.commit()
    return APIResponse(message="Service deleted.", data={"deleted": True, "id": str(service_id)})
