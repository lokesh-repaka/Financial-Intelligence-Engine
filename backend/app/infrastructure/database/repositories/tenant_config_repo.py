from typing import Optional, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from app.core.interfaces.repo_interface import ITenantConfigRepo
from app.domain.models.tenant_config import TenantConfig

class PostgresTenantConfigRepo(ITenantConfigRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_tenant(self, tenant_id: UUID) -> Optional[Dict[str, Any]]:
        result = await self.session.execute(select(TenantConfig).where(TenantConfig.tenant_id == tenant_id))
        row = result.scalar_one_or_none()
        if row:
            return {
                "materiality_threshold": float(row.materiality_threshold),
                "rule_weight": float(row.rule_weight),
                "stat_weight": float(row.stat_weight),
                "if_weight": float(row.if_weight),
                "ae_weight": float(row.ae_weight),
                "lstm_weight": float(row.lstm_weight),
                "high_score_min": row.high_score_min,
                "medium_score_min": row.medium_score_min
            }
        return None

    async def upsert(self, tenant_id: UUID, config_data: Dict[str, Any]) -> Dict[str, Any]:
        stmt = pg_insert(TenantConfig).values(tenant_id=tenant_id, **config_data)
        stmt = stmt.on_conflict_do_update(
            index_elements=["tenant_id"],
            set_=config_data
        ).returning(TenantConfig)
        
        result = await self.session.execute(stmt)
        row = result.scalar_one()
        return {
            "materiality_threshold": float(row.materiality_threshold),
            "rule_weight": float(row.rule_weight),
            "stat_weight": float(row.stat_weight),
            "if_weight": float(row.if_weight),
            "ae_weight": float(row.ae_weight),
            "lstm_weight": float(row.lstm_weight),
            "high_score_min": row.high_score_min,
            "medium_score_min": row.medium_score_min
        }
