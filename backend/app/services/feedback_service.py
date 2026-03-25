from typing import Dict, Any, List
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from app.core.interfaces.repo_interface import IFeedbackRepo, IAnomalyRepo
from app.domain.models.model_metrics import ModelMetrics
from app.domain.models.feedback import FeedbackType
from app.services.mlflow_tracker import MLflowTracker
import logging

logger = logging.getLogger(__name__)

class FeedbackService:
    def __init__(self, db: AsyncSession, feedback_repo: IFeedbackRepo, anomaly_repo: IAnomalyRepo):
        self._db = db
        self._feedback_repo = feedback_repo
        self._anomaly_repo = anomaly_repo
        self._mlflow = MLflowTracker()

    async def submit_feedback(self, tenant_id: UUID, anomaly_id: UUID, feedback_type: str, comment: str = None) -> Any:
        # 1. Persist feedback
        data = {
            "anomaly_id": anomaly_id,
            "tenant_id": tenant_id,
            "feedback_type": feedback_type,
            "comment": comment
        }
        feedback = await self._feedback_repo.create(data)
        
        # 2. Update Model Metrics (GAP-6.13)
        # Fetch the anomaly to see which tools were used
        anomaly = await self._anomaly_repo.get_by_transaction_id(anomaly_id) # actually it's by anomaly ID in real app usually, but our repo has get_by_transaction_id. I'll use a direct select for now.
        
        # We need the anomaly record to know which tools to update
        from app.domain.models.anomaly import Anomaly
        result = await self._db.execute(select(Anomaly).where(Anomaly.id == anomaly_id))
        anomaly_obj = result.scalar_one_or_none()
        
        if anomaly_obj and anomaly_obj.tools_used:
            # For each tool that was used, update its historical precision
            # If TRUE_POSITIVE -> increment true_positives
            # If FALSE_POSITIVE -> increment false_positives
            # total_predictions = true_positives + false_positives
            
            # primary tools
            tools = anomaly_obj.tools_used.get("primary", [])
            
            for tool_name_display in tools:
                # Map display name back to slug
                tool_slug = tool_name_display.lower().replace(" ", "_")
                
                await self._update_tool_precision(tenant_id, tool_slug, feedback_type)

        await self._db.commit()
        return feedback

    async def _update_tool_precision(self, tenant_id: UUID, model_name: str, feedback_type: str):
        # Fetch current metrics
        result = await self._db.execute(
            select(ModelMetrics).where(ModelMetrics.tenant_id == tenant_id, ModelMetrics.model_name == model_name)
        )
        metrics = result.scalar_one_or_none()
        
        if not metrics:
            metrics = ModelMetrics(tenant_id=tenant_id, model_name=model_name)
            self._db.add(metrics)
            await self._db.flush()

        metrics.total_predictions += 1
        if feedback_type == FeedbackType.TRUE_POSITIVE:
            metrics.true_positives += 1
        elif feedback_type == FeedbackType.FALSE_POSITIVE:
            metrics.false_positives += 1
            
        # Recalculate Precision
        if (metrics.true_positives + metrics.false_positives) > 0:
            metrics.precision = metrics.true_positives / (metrics.true_positives + metrics.false_positives)
        
        # Log to MLflow (GAP-6.9)
        self._mlflow.log_metrics({
            f"{model_name}_precision": float(metrics.precision),
            f"{model_name}_total_feedback": metrics.total_predictions
        })
