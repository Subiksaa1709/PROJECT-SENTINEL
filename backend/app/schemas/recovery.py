from datetime import datetime
from typing import Any, Dict, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class RecoveryRequestCreate(BaseModel):
    action_type: Optional[str] = Field(default=None, pattern=r"^(RESTART_SERVICE|REDUCE_LOAD|RESTORE_SERVICE)$")
    notes: str = Field(default="", max_length=1000)


class RecoveryApprovalRequest(BaseModel):
    approved: bool
    comment: str = Field(default="", max_length=1000)


class RecoveryActionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    service_id: UUID
    service_name: Optional[str] = None
    incident_code: Optional[str] = None
    action_code: str
    action_type: str
    title: str
    description: str
    is_simulated: bool
    requires_approval: bool
    approval_status: str
    execution_status: str
    requested_by: str
    approved_by: Optional[str] = None
    notes: str
    result_summary: str
    before_metrics: Dict[str, Any]
    after_metrics: Dict[str, Any]
    created_at: datetime
    updated_at: datetime
    executed_at: Optional[datetime] = None


class RecoveryHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    recovery_action_id: UUID
    incident_id: UUID
    service_id: UUID
    event_stage: str
    actor: str
    status_snapshot: str
    summary: str
    before_metrics: Dict[str, Any]
    after_metrics: Dict[str, Any]
    is_simulated: bool
    recorded_at: datetime


class RecoveryVerificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    recovery_action_id: UUID
    incident_id: UUID
    service_id: UUID
    service_name: Optional[str] = None
    outcome: str
    service_status: str
    checks_json: Dict[str, Any]
    before_metrics: Dict[str, Any]
    after_metrics: Dict[str, Any]
    summary: str
    is_simulated: bool
    verified_at: datetime
