from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class IncidentCreateRequest(BaseModel):
    service_id: UUID
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(min_length=5, max_length=3000)
    severity: str = Field(default="HIGH", pattern=r"^(LOW|MEDIUM|HIGH|CRITICAL)$")
    probable_root_cause: Optional[str] = Field(default=None, max_length=2000)
    recommended_action: str = Field(default="RESTART_SERVICE", pattern=r"^(RESTART_SERVICE|REDUCE_LOAD|RESTORE_SERVICE)$")


class IncidentStatusUpdateRequest(BaseModel):
    status: str = Field(pattern=r"^(OPEN|INVESTIGATING|RECOVERING|RESOLVED|FAILED)$")
    note: str = Field(default="", max_length=1000)


class IncidentNoteRequest(BaseModel):
    note: str = Field(min_length=2, max_length=1500)


class IncidentTimelineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    event_type: str
    actor: str
    from_status: Optional[str] = None
    to_status: Optional[str] = None
    note: str
    metadata_json: Dict[str, Any]
    created_at: datetime


class RootCauseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    service_id: UUID
    service_name: Optional[str] = None
    incident_code: Optional[str] = None
    detected_issue: str
    probable_root_cause: str
    is_confirmed: bool
    confidence_level: str
    confidence_rationale: str
    recommended_action: str
    supporting_evidence: List[Dict[str, Any]]
    analysis_source: str
    created_at: datetime
    updated_at: datetime


class IncidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    service_id: UUID
    service_name: Optional[str] = None
    incident_code: str
    title: str
    description: str
    issue_key: str
    severity: str
    status: str
    recommended_action: str
    confidence_level: str
    occurrence_count: int
    verification_outcome: Optional[str] = None
    data_source: str
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime] = None


class IncidentDetailOut(IncidentOut):
    timeline: List[IncidentTimelineOut] = Field(default_factory=list)
    root_causes: List[RootCauseOut] = Field(default_factory=list)
