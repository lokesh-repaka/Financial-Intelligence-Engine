from typing import List, Optional, Tuple, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, insert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from app.core.interfaces.repo_interface import ITransactionRepo
from app.domain.models.transaction import Transaction

class PostgresTransactionRepo(ITransactionRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def bulk_insert(self, records: List[Dict[str, Any]]) -> int:
        if not records:
            return 0
        
        batch_size = 1000
        total_inserted = 0
        
        for i in range(0, len(records), batch_size):
            batch = records[i:i + batch_size]
            # Using on_conflict_do_nothing as per plan
            stmt = pg_insert(Transaction).values(batch)
            stmt = stmt.on_conflict_do_nothing(
                index_elements=["tenant_id", "transaction_id"]
            )
            
            result = await self.session.execute(stmt)
            total_inserted += result.rowcount
            
        await self.session.flush()
        return total_inserted

    async def get_by_id(self, id: UUID) -> Optional[Transaction]:
        result = await self.session.execute(select(Transaction).where(Transaction.id == id))
        return result.scalar_one_or_none()

    async def list_paginated(self, page: int, limit: int, filters: Dict[str, Any]) -> Tuple[List[Transaction], int]:
        query = select(Transaction)
        
        if "tenant_id" in filters:
            query = query.where(Transaction.tenant_id == filters["tenant_id"])
        
        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total = await self.session.execute(count_query)
        total_count = total.scalar() or 0
        
        # Paginate
        query = query.offset((page - 1) * limit).limit(limit).order_by(Transaction.date.desc())
        result = await self.session.execute(query)
        return list(result.scalars().all()), total_count

    async def get_by_tenant(self, tenant_id: UUID, filters: Dict[str, Any]) -> List[Transaction]:
        query = select(Transaction).where(Transaction.tenant_id == tenant_id)
        # Apply more filters if needed
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def get_unanalyzed_ids(self, tenant_id: UUID) -> List[UUID]:
        from app.domain.models.anomaly import Anomaly
        from sqlalchemy import outerjoin
        
        query = (
            select(Transaction.id)
            .outerjoin(Anomaly, Transaction.id == Anomaly.transaction_id)
            .where(Transaction.tenant_id == tenant_id)
            .where(Anomaly.id == None)
        )
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def count_since(self, tenant_id: UUID, since_date: Any) -> int:
        query = (
            select(func.count(Transaction.id))
            .where(Transaction.tenant_id == tenant_id)
            .where(Transaction.created_at >= since_date)
        )
        result = await self.session.execute(query)
        return result.scalar() or 0
