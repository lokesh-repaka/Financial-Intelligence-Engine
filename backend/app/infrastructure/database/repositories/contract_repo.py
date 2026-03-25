from typing import List, Dict, Any, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from app.domain.models.contract import Contract
import logging

logger = logging.getLogger(__name__)

class PostgresContractRepo:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def create(self, data: Dict[str, Any]) -> Contract:
        contract = Contract(**data)
        self._session.add(contract)
        await self._session.flush()
        return contract

    async def get_by_id(self, contract_id: UUID) -> Optional[Contract]:
        result = await self._session.execute(select(Contract).where(Contract.id == contract_id))
        return result.scalar_one_or_none()

    async def get_by_tenant(self, tenant_id: UUID) -> List[Contract]:
        result = await self._session.execute(select(Contract).where(Contract.tenant_id == tenant_id))
        return list(result.scalars().all())

    async def search_evidence(self, tenant_id: UUID, embedding: List[float], limit: int = 3) -> List[Dict[str, Any]]:
        """Semantic search using pgvector."""
        # Convert list to string for pgvector '<->' operator or use parameter
        # Here we use raw text SQL for vector distance because sqlalchemy support can be tricky without specialized extensions
        query = text("""
            SELECT id, title, raw_text, 1 - (embedding <=> :emb) as similarity
            FROM contracts
            WHERE tenant_id = :tenant_id
            ORDER BY embedding <=> :emb
            LIMIT :limit
        """)
        
        # pgvector expects '[v1,v2,...]'
        emb_str = f"[{','.join(map(str, embedding))}]"
        
        result = await self._session.execute(query, {
            "tenant_id": tenant_id,
            "emb": emb_str,
            "limit": limit
        })
        
        return [{"id": r[0], "title": r[1], "text": r[2], "similarity": float(r[3])} for r in result.all()]
