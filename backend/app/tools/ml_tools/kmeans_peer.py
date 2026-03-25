import joblib
import os
import numpy as np
from typing import Dict, Any
from app.core.interfaces.tool_interface import ITool, ToolResult
import logging

logger = logging.getLogger(__name__)

class KMeansPeerTool(ITool):
    def __init__(self, model_dir: str = "ml_training/artifacts/kmeans"):
        self.model_path = os.path.join(model_dir, "kmeans_model.joblib")
        self.scaler_path = os.path.join(model_dir, "kmeans_scaler.joblib")
        self.mapping_path = os.path.join(model_dir, "vendor_clusters.joblib")
        self._model = None
        self._scaler = None
        self._mapping = None

    def _load_models(self):
        if self._model is None:
            if os.path.exists(self.model_path):
                self._model = joblib.load(self.model_path)
                self._scaler = joblib.load(self.scaler_path)
                self._mapping = joblib.load(self.mapping_path)
            else:
                logger.warning("K-Means models not found. Peer group analysis will be disabled.")

    @property
    def name(self) -> str:
        return "kmeans_peer"

    @property
    def description(self) -> str:
        return "Peer group anomaly detection using K-Means clustering. Detects vendors behaving unlike their peers."

    async def run(self, input_data: Dict[str, Any]) -> ToolResult:
        self._load_models()
        if self._model is None:
            return ToolResult(score=0.0, is_anomaly=False, raw_output={"reason": "model_not_found"}, confidence=0.0)

        try:
            vendor_id = input_data.get("vendor_id")
            amount = float(input_data.get("amount", 0))
            
            # 1. Get vendor's assigned cluster
            cluster_id = self._mapping.get(vendor_id)
            if cluster_id is None:
                return ToolResult(score=0.0, is_anomaly=False, raw_output={"reason": "new_vendor"}, confidence=0.0)

            # 2. Get cluster centroid (representative behavior for this group)
            centroid = self._model.cluster_centers_[cluster_id]
            # Features: [avg_amount, txn_count, std_amount]
            group_avg_amount = centroid[0]
            
            # 3. Compute simple distance score (how far is this txn from group average)
            # In a full implementation, we'd use Mahalanobis distance if we had the covariance matrix
            # For now, we'll use deviation from the group's expected amount
            
            # Feature extraction for current context (we only have amount right now)
            # A more advanced version would use the vendor's updated aggregate features
            
            diff = abs(amount - group_avg_amount)
            # Normalize based on group average
            score = float(np.clip(diff / (group_avg_amount + 1), 0.0, 1.0))
            
            is_anomaly = score > 0.7 # High threshold for peer group deviation

            return ToolResult(
                score=score,
                is_anomaly=is_anomaly,
                raw_output={
                    "cluster_id": int(cluster_id),
                    "group_avg_amount": float(group_avg_amount),
                    "deviation": float(diff)
                },
                confidence=0.7
            )

        except Exception as e:
            logger.error(f"K-Means inference failed: {str(e)}")
            return ToolResult(score=0.5, is_anomaly=False, raw_output={"error": str(e)}, confidence=0.0)
