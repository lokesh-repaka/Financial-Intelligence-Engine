import joblib
import numpy as np
import os
import mlflow.sklearn
from typing import Dict, Any, Optional
from app.core.interfaces.tool_interface import ITool, ToolResult
from app.core.ml.constants import FEATURE_COLUMNS
import logging

from uuid import UUID
from app.core.ml.model_registry import model_registry
from app.core.interfaces.agent_interface import AgentContext

logger = logging.getLogger(__name__)

class IsolationForestTool(ITool):
    def __init__(self, model_path: str = None, model_uri: str = None):
        self.model_path = model_path
        self.model_uri = model_uri
        self._model_cache: Dict[str, Any] = {} # tenant_id -> model
        self._override_path: Optional[str] = None

    @property
    def name(self) -> str:
        return "isolation_forest"

    @property
    def description(self) -> str:
        return "Unsupervised ML model trained on historical transaction patterns. Detects transactions that are globally unusual across all features."

    def set_model_path(self, path: str):
        """Set a specific model file path to use for inference, bypassing registry/cache."""
        self._override_path = path
        # Clear cache to ensure we use the new path if we were using cached models
        self._model_cache.clear()

    def _get_model(self, tenant_id: UUID):
        # 0. Check for override path
        if self._override_path and os.path.exists(self._override_path):
            try:
                model = joblib.load(self._override_path)
                logger.info(f"Isolation Forest loaded from override path: {self._override_path}")
                return model
            except Exception as e:
                logger.error(f"Failed to load Isolation Forest from override path {self._override_path}: {str(e)}")

        cache_key = str(tenant_id)
        if cache_key in self._model_cache:
            return self._model_cache[cache_key]

        # 1. Resolve path via Registry
        path = model_registry.get_model_path(tenant_id, "isolation_forest", "isolation_forest.joblib")
        
        if os.path.exists(path):
            try:
                model = joblib.load(path)
                self._model_cache[cache_key] = model
                logger.info(f"Isolation Forest loaded for tenant {tenant_id} from {path}")
                return model
            except Exception as e:
                logger.error(f"Failed to load Isolation Forest for {tenant_id}: {str(e)}")
        
        return None

    def clear_cache(self, tenant_id: Optional[UUID] = None):
        if tenant_id:
            self._model_cache.pop(str(tenant_id), None)
        else:
            self._model_cache.clear()

    async def run(self, input_data: Dict[str, Any]) -> ToolResult:
        # Compatibility: handle both raw dict and AgentContext
        tenant_id = None
        if "context" in input_data and isinstance(input_data["context"], AgentContext):
            tenant_id = input_data["context"].tenant_id
        
        if not tenant_id:
            # Fallback to foundation if no tenant context
            tenant_id = UUID("00000000-0000-0000-0000-000000000000")

        model = self._get_model(tenant_id)
        if model is None:
            return ToolResult(
                score=0.5, 
                is_anomaly=False, 
                raw_output={"error": "model_not_found"}, 
                confidence=0.0
            )

        try:
            # 1. Extract features in correct order
            features = []
            for col in FEATURE_COLUMNS:
                val = input_data.get(col)
                # Handle boolean for is_weekend
                if col == "is_weekend":
                    val = 1 if val else 0
                # Handle missing values (same as training)
                if val is None:
                    val = 0
                features.append(float(val))

            X = np.array([features])

            # 2. Predict
            prediction = model.predict(X)[0] # 1 for normal, -1 for anomaly
            decision_score = model.decision_function(X)[0] # negative is anomaly

            # 3. Normalize score to 0.0 - 1.0
            # decision_function typically ranges from -0.5 to 0.5
            # We want higher score for anomalies
            raw = -decision_score # Invert: higher = worse
            # Map typical range [-0.5, 0.5] to [0, 1]
            normalized_score = float(np.clip((raw + 0.2) / 0.7, 0.0, 1.0))

            return ToolResult(
                score=normalized_score,
                is_anomaly=(prediction == -1),
                raw_output={
                    "decision_score": float(decision_score),
                    "prediction": int(prediction)
                },
                confidence=0.9
            )

        except Exception as e:
            logger.error(f"Isolation Forest inference failed: {str(e)}")
            return ToolResult(
                score=0.5,
                is_anomaly=False,
                raw_output={"error": str(e)},
                confidence=0.0
            )
