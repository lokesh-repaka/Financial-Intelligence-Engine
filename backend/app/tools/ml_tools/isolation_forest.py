import joblib
import numpy as np
import os
from typing import Dict, Any
from app.core.interfaces.tool_interface import ITool, ToolResult
from app.core.ml.constants import FEATURE_COLUMNS
import logging

logger = logging.getLogger(__name__)

class IsolationForestTool(ITool):
    def __init__(self, model_path: str):
        self.model_path = model_path
        self.model = None
        self._load_model()

    @property
    def name(self) -> str:
        return "isolation_forest"

    @property
    def description(self) -> str:
        return "Unsupervised ML model trained on historical transaction patterns. Detects transactions that are globally unusual across all features."

    def _load_model(self):
        if os.path.exists(self.model_path):
            try:
                self.model = joblib.load(self.model_path)
                logger.info(f"Isolation Forest model loaded from {self.model_path}")
            except Exception as e:
                logger.error(f"Failed to load Isolation Forest model: {str(e)}")
        else:
            logger.warning(f"Isolation Forest model not found at {self.model_path}")

    async def run(self, input_data: Dict[str, Any]) -> ToolResult:
        if self.model is None:
            # Attempt to reload if not loaded (e.g. if it was just trained)
            self._load_model()
            if self.model is None:
                return ToolResult(
                    score=0.5, 
                    is_anomaly=False, 
                    raw_output={"error": "model_not_trained"}, 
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
            prediction = self.model.predict(X)[0] # 1 for normal, -1 for anomaly
            decision_score = self.model.decision_function(X)[0] # negative is anomaly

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
