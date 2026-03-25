from typing import List, Dict, Any, Optional
from uuid import UUID
from app.core.interfaces.repo_interface import IContractRepo
from app.services.embedding_service import LocalEmbeddingService
import logging

logger = logging.getLogger(__name__)

class FactRAGAgent:
    def __init__(self, contract_repo: IContractRepo, embedding_service: LocalEmbeddingService):
        self._repo = contract_repo
        self._embed = embedding_service

    async def get_evidence(self, tenant_id: UUID, query_text: str, limit: int = 3) -> List[Dict[str, Any]]:
        """
        Retrieves relevant contract clauses for a given query (e.g. "What is the billing limit for Vendor X?").
        """
        logger.info(f"FactRAG: Searching evidence for query: '{query_text}'")
        
        # 1. Generate embedding for query
        embedding = self._embed.embed_text(query_text)
        
        # 2. Search vector DB
        results = await self._repo.search_evidence(tenant_id, embedding, limit=limit)
        
        # 3. Format/Filter
        # We only return results with a certain similarity threshold
        threshold = 0.3
        filtered = [r for r in results if r["similarity"] > threshold]
        
        return filtered
