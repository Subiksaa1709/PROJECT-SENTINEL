from datetime import datetime
from typing import Any, Dict, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict


class AnomalyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    service_id: UUID
    service_name: Optional[str] = None
    metric_name: str
    observed_value: str
    expected_threshold: str
    severity: str
    issue_key: str
    explanation: str
    statistical_context: Dict[str, Any]
    is_acknowledged: bool
    data_source: str
    detected_at: datetime
