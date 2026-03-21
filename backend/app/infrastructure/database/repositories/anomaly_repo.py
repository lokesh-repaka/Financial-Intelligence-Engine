from typing import List, Optional, Tuple, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, insert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from app.core.interfaces.repo_interface import IAnomalyRepo
from app.domain.models.anomaly import Anomaly

class PostgresAnomalyRepo(IAnomalyRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def upsert(self, anomaly_data: Dict[str, Any]) -> Anomaly:
        stmt = pg_insert(Anomaly).values(anomaly_data)
        stmt = stmt.on_conflict_do_update(
            index_elements=["transaction_id"],
            set_={k: v for k, v in anomaly_data.items() if k != "transaction_id"}
        ).returning(Anomaly)
        
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def get_by_transaction_id(self, txn_id: UUID) -> Optional[Anomaly]:
        result = await self.session.execute(select(Anomaly).where(Anomaly.transaction_id == txn_id))
        return result.scalar_one_or_none()

    async def list_paginated(self, page: int, limit: int, filters: Dict[str, Any]) -> Tuple[List[Anomaly], int]:
        query = select(Anomaly)
        
        if "risk_level" in filters:
            query = query.where(Anomaly.risk_level == filters["risk_level"])
        
        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total = await self.session.execute(count_query)
        total_count = total.scalar() or 0
        
        # Paginate
        query = query.offset((page - 1) * limit).limit(limit).order_by(Anomaly.created_at.desc())
        result = await self.session.execute(query)
        return list(result.scalars().all()), total_count

    async def get_summary_stats(self, tenant_id: UUID, date_from: Any, date_to: Any) -> Dict[str, Any]:
        # Stub for summary stats logic (will involve joins with transactions)
        return {"tenant_id": tenant_id, "high_risk": 0}
