from typing import Optional, Dict, Any, List
from uuid import UUID
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert as pg_insert
from app.core.interfaces.repo_interface import IFeatureRepo
from app.domain.models.feature import Feature
from app.domain.models.transaction import Transaction

logger = logging.getLogger(__name__)

class PostgresFeatureRepo(IFeatureRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def upsert(self, feature_data: Dict[str, Any]) -> Feature:
        stmt = pg_insert(Feature).values(feature_data)
        stmt = stmt.on_conflict_do_update(
            index_elements=["transaction_id"],
            set_={k: v for k, v in feature_data.items() if k != "transaction_id"}
        ).returning(Feature)
        
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def bulk_upsert(self, records: List[Dict[str, Any]]) -> int:
        if not records:
            return 0
        
        # Define update columns explicitly to be safe and fast
        update_cols = [
            "z_score", "rolling_avg_30d", "deviation_ratio", 
            "user_avg_amount", "user_std_amount", "amount_vs_user_avg",
            "amount_vs_vendor_avg", "amount_vs_account_avg",
            "day_of_week", "hour_of_day", "is_weekend", "is_month_end",
            "txn_count_last_24h", "txn_count_last_7d", "freq_ratio"
        ]
        
        count = 0
        batch_size = 1000
        for i in range(0, len(records), batch_size):
            batch = records[i:i+batch_size]
            stmt = pg_insert(Feature).values(batch)
            
            update_dict = {col: stmt.excluded[col] for col in update_cols if col in batch[0]}
            
            stmt = stmt.on_conflict_do_update(
                index_elements=["transaction_id"],
                set_=update_dict
            )
            
            try:
                result = await self.session.execute(stmt)
                count += result.rowcount
            except Exception as e:
                logger.error(f"Bulk upsert failed for batch {i//batch_size}: {str(e)}")
                raise
                
        return count

    async def get_by_transaction_id(self, txn_id: UUID) -> Optional[Feature]:
        result = await self.session.execute(select(Feature).where(Feature.transaction_id == txn_id))
        return result.scalar_one_or_none()

    async def count_by_tenant(self, tenant_id: UUID) -> int:
        query = (
            select(func.count(Feature.transaction_id))
            .join(Transaction, Feature.transaction_id == Transaction.id)
            .where(Transaction.tenant_id == tenant_id)
        )
        result = await self.session.execute(query)
        return result.scalar() or 0
