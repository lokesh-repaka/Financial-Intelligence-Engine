from typing import List, Dict, Any, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from app.domain.models.playbook import RemediationPlaybook
import logging

logger = logging.getLogger(__name__)

class PostgresPlaybookRepo:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def create(self, data: Dict[str, Any]) -> RemediationPlaybook:
        playbook = RemediationPlaybook(**data)
        self._session.add(playbook)
        await self._session.flush()
        return playbook

    async def search_remediation(self, tenant_id: UUID, embedding: List[float], limit: int = 1) -> Optional[Dict[str, Any]]:
        """Find best matching remediation playbook."""
        query = text("""
            SELECT anomaly_type, description, steps, 1 - (embedding <=> :emb) as similarity
            FROM remediation_playbooks
            WHERE tenant_id = :tenant_id
            ORDER BY embedding <=> :emb
            LIMIT :limit
        """)
        
        emb_str = f"[{','.join(map(str, embedding))}]"
        
        result = await self._session.execute(query, {
            "tenant_id": tenant_id,
            "emb": emb_str,
            "limit": limit
        })
        
        row = result.fetchone()
        if row:
            return {"type": row[0], "description": row[1], "steps": row[2], "similarity": float(row[3])}
        return None
