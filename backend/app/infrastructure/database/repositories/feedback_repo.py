from typing import List, Dict, Any, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, update
from app.domain.models.feedback import AnomalyFeedback
import logging

logger = logging.getLogger(__name__)

class PostgresFeedbackRepo:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def create(self, data: Dict[str, Any]) -> AnomalyFeedback:
        # Check if feedback already exists for this anomaly
        existing = await self.get_by_anomaly_id(data["anomaly_id"])
        if existing:
            # Update existing
            for key, value in data.items():
                setattr(existing, key, value)
            await self._session.flush()
            return existing
            
        feedback = AnomalyFeedback(**data)
        self._session.add(feedback)
        await self._session.flush()
        return feedback

    async def get_by_anomaly_id(self, anomaly_id: UUID) -> Optional[AnomalyFeedback]:
        result = await self._session.execute(
            select(AnomalyFeedback).where(AnomalyFeedback.anomaly_id == anomaly_id)
        )
        return result.scalar_one_or_none()

    async def get_unprocessed_count(self, tenant_id: UUID) -> int:
        result = await self._session.execute(
            select(func.count())
            .select_from(AnomalyFeedback)
            .where(AnomalyFeedback.tenant_id == tenant_id)
            .where(AnomalyFeedback.is_processed == False)
        )
        return result.scalar() or 0

    async def mark_processed(self, tenant_id: UUID):
        await self._session.execute(
            update(AnomalyFeedback)
            .where(AnomalyFeedback.tenant_id == tenant_id)
            .values(is_processed=True)
        )
