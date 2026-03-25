from fastapi import APIRouter, Depends, HTTPException, status
from uuid import UUID
from typing import List
from app.api.dependencies import get_current_tenant, get_anomaly_repo, get_feedback_repo, get_db
from app.domain.schemas.feedback import FeedbackCreate, FeedbackRead
from app.services.feedback_service import FeedbackService
from app.services.model_retrainer import ModelRetrainer
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()

def get_feedback_service(
    db: AsyncSession = Depends(get_db),
    anomaly_repo = Depends(get_anomaly_repo),
    feedback_repo = Depends(get_feedback_repo)
) -> FeedbackService:
    return FeedbackService(db, feedback_repo, anomaly_repo)

@router.post("/", response_model=FeedbackRead, status_code=status.HTTP_201_CREATED)
async def submit_feedback(
    payload: FeedbackCreate,
    tenant_id: UUID = Depends(get_current_tenant),
    service: FeedbackService = Depends(get_feedback_service),
    feedback_repo = Depends(get_feedback_repo)
):
    """
    Submits user feedback for an anomaly.
    Triggers model precision updates and potentially retraining.
    """
    try:
        feedback = await service.submit_feedback(
            tenant_id=tenant_id,
            anomaly_id=payload.anomaly_id,
            feedback_type=payload.feedback_type,
            comment=payload.comment
        )
        
        # Check for retraining
        retrainer = ModelRetrainer(feedback_repo)
        await retrainer.check_and_trigger_retraining(tenant_id)
        
        return feedback
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
