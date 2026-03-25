from typing import List, Dict, Any, Optional
from uuid import UUID
from app.core.interfaces.repo_interface import IPlaybookRepo
from app.services.embedding_service import LocalEmbeddingService
import logging

logger = logging.getLogger(__name__)

class SolverRAGAgent:
    def __init__(self, playbook_repo: IPlaybookRepo, embedding_service: LocalEmbeddingService):
        self._repo = playbook_repo
        self._embed = embedding_service

    async def get_remediation(self, tenant_id: UUID, anomaly_description: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves the most relevant remediation playbook based on an anomaly description.
        """
        logger.info(f"SolverRAG: Searching remediation for: '{anomaly_description[:100]}...'")
        
        # 1. Generate embedding for anomaly description
        embedding = self._embed.embed_text(anomaly_description)
        
        # 2. Search vector DB
        result = await self._repo.search_remediation(tenant_id, embedding, limit=1)
        
        # 3. Format
        if result and result["similarity"] > 0.4:
            return result
        return None
