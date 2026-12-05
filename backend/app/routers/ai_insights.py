from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database.models import AIInsight, User
from app.database.session import get_db
from app.dependencies.auth import get_current_user
from app.schemas.ai import AIGenerateRequest, AIInsightOut
from app.schemas.common import APIResponse
from app.services.ai_service import generate_ai_insight

router = APIRouter(prefix="/api/ai-insights", tags=["AI Insights"])


@router.get("", response_model=APIResponse[List[AIInsightOut]])
def list_ai_insights(
    insight_type: Optional[str] = Query(default=None),
    service_id: Optional[UUID] = Query(default=None),
    incident_id: Optional[UUID] = Query(default=None),
    q: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(AIInsight).where(AIInsight.user_id == current_user.id)
    if insight_type:
        stmt = stmt.where(AIInsight.insight_type == insight_type.upper())
    if service_id:
        stmt = stmt.where(AIInsight.service_id == service_id)
    if incident_id:
        stmt = stmt.where(AIInsight.incident_id == incident_id)

    rows = db.scalars(stmt.order_by(desc(AIInsight.created_at)).limit(100)).all()
    if q:
        needle = q.strip().lower()
        rows = [
            r
            for r in rows
            if needle in r.title.lower() or needle in r.summary.lower()
        ]
    return APIResponse(
        message="AI insights retrieved.",
        data=[AIInsightOut.model_validate(r) for r in rows],
    )


@router.post("/generate", response_model=APIResponse[AIInsightOut], status_code=201)
async def create_ai_insight(
    payload: AIGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    insight = await generate_ai_insight(db, current_user, payload)
    return APIResponse(
        message="AI insight generated." if not insight.is_demonstration else "Demonstration AI insight generated.",
        data=AIInsightOut.model_validate(insight),
    )
