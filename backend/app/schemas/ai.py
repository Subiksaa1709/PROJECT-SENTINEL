from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class AIGenerateRequest(BaseModel):
    insight_type: str = Field(
        default="OPERATIONAL_SUMMARY",
        pattern=r"^(OPERATIONAL_SUMMARY|ANOMALY_EXPLANATION|INCIDENT_ANALYSIS|ROOT_CAUSE_HYPOTHESIS|PERFORMANCE_RECOMMENDATION|RECOVERY_RECOMMENDATION)$",
    )
    service_id: Optional[UUID] = None
    incident_id: Optional[UUID] = None
    anomaly_id: Optional[UUID] = None
    custom_prompt: Optional[str] = Field(default=None, max_length=1500)


class AIInsightOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    service_id: Optional[UUID] = None
    incident_id: Optional[UUID] = None
    anomaly_id: Optional[UUID] = None
    insight_type: str
    title: str
    summary: str
    recommendations: List[str]
    confidence_note: str
    provider: str
    model_name: str
    is_demonstration: bool
    evidence_refs: Dict[str, Any]
    created_at: datetime
