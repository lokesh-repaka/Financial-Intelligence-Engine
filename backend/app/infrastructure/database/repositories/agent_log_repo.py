from typing import List, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.interfaces.repo_interface import IAgentLogRepo
from app.domain.models.agent_log import AgentLog

class PostgresAgentLogRepo(IAgentLogRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def append_log(self, log_data: Dict[str, Any]) -> AgentLog:
        log = AgentLog(**log_data)
        self.session.add(log)
        await self.session.flush()
        return log

    async def get_logs_for_transaction(self, txn_id: UUID) -> List[AgentLog]:
        result = await self.session.execute(
            select(AgentLog).where(AgentLog.transaction_id == txn_id).order_by(AgentLog.created_at.asc())
        )
        return list(result.scalars().all())

    async def get_recent_logs_for_tenant(self, tenant_id: UUID, limit: int = 20) -> List[AgentLog]:
        from app.domain.models.transaction import Transaction
        result = await self.session.execute(
            select(AgentLog)
            .join(Transaction, AgentLog.transaction_id == Transaction.id)
            .where(Transaction.tenant_id == tenant_id)
            .order_by(AgentLog.created_at.desc())
            .limit(limit)
        )
        return list(reversed(result.scalars().all()))
