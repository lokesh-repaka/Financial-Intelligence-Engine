from typing import Dict, Any, List, Optional
import numpy as np
import logging
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.domain.models.model_metrics import ModelMetrics
from app.core.interfaces.tool_interface import ToolResult

logger = logging.getLogger(__name__)

class ConfidenceEngine:
    def __init__(self, db: AsyncSession):
        self._db = db

    async def calculate_confidence(
        self, 
        tenant_id: UUID,
        tool_results: Dict[str, ToolResult],
        risk_level: str,
        evidence_refs: List[Dict[str, Any]],
        history_len: int
    ) -> Dict[str, Any]:
        """
        Computes weighted confidence score (0.0 - 1.0) based on 4 factors.
        """
        # 1. Factor: Model Agreement (Consensus)
        is_anomaly = risk_level in ("Medium", "High")
        agreements = [1 if res.is_anomaly == is_anomaly else 0 for res in tool_results.values()]
        agreement_score = sum(agreements) / len(tool_results) if tool_results else 0.0

        # 2. Factor: Model Precision (Historical Accuracy)
        # Fetch metrics for all tools from DB
        metrics_map = await self._get_model_metrics(tenant_id)
        
        # Calculate precision-weighted agreement
        weighted_sum = 0.0
        total_precision = 0.0
        for name, res in tool_results.items():
            precision = float(metrics_map.get(name, 0.8)) # Default to 0.8
            if res.is_anomaly == is_anomaly:
                weighted_sum += precision
            total_precision += precision
        
        precision_score = weighted_sum / total_precision if total_precision > 0 else 0.0

        # 3. Factor: Evidence Strength (RAG)
        # Boost confidence if we have high-similarity contract matches
        evidence_score = 0.0
        if evidence_refs:
            max_sim = max([e.get("similarity", 0.0) for e in evidence_refs])
            evidence_score = float(np.clip(max_sim, 0.0, 1.0))

        # 4. Factor: Historical Context (Data Quality)
        history_score = float(np.clip(history_len / 10.0, 0.0, 1.0))

        # --- Weighted Blend ---
        # Weights: Agreement (40%), Precision (30%), Evidence (20%), History (10%)
        # Note: If no evidence, redistribute that weight to Agreement and Precision
        w_agreement = 0.4
        w_precision = 0.3
        w_evidence = 0.2
        w_history = 0.1

        if not evidence_refs:
            w_agreement += 0.1
            w_precision += 0.1
            w_evidence = 0.0

        final_score = (
            (agreement_score * w_agreement) +
            (precision_score * w_precision) +
            (evidence_score * w_evidence) +
            (history_score * w_history)
        )

        breakdown = {
            "agreement": round(agreement_score, 3),
            "precision_weight": round(precision_score, 3),
            "evidence": round(evidence_score, 3),
            "history": round(history_score, 3)
        }

        return {
            "score": round(float(np.clip(final_score, 0.0, 1.0)), 3),
            "breakdown": breakdown
        }

    async def _get_model_metrics(self, tenant_id: UUID) -> Dict[str, float]:
        """Fetches precision metrics for all models."""
        try:
            result = await self._db.execute(
                select(ModelMetrics.model_name, ModelMetrics.precision)
                .where(ModelMetrics.tenant_id == tenant_id)
            )
            return {row[0]: float(row[1]) for row in result.all()}
        except Exception as e:
            logger.warning(f"Failed to fetch model metrics: {e}")
            return {}
