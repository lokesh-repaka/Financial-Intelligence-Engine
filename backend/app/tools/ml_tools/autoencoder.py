import torch
import numpy as np
import joblib
import os
from typing import Dict, Any
from app.core.interfaces.tool_interface import ITool, ToolResult
from app.core.ml.constants import FEATURE_COLUMNS
from app.core.ml.autoencoder_model import AutoencoderModel
import logging

logger = logging.getLogger(__name__)

class AutoencoderTool(ITool):
    def __init__(self, model_path: str, scaler_path: str, threshold_path: str):
        self.model_path = model_path
        self.scaler_path = scaler_path
        self.threshold_path = threshold_path
        
        self.model = None
        self.scaler = None
        self.threshold = 0.01 # Default fallback
        
        self._load_assets()

    @property
    def name(self) -> str:
        return "autoencoder"

    @property
    def description(self) -> str:
        return "Deep learning model that detects anomalies based on reconstruction error. Effective for subtle behavioral outliers."

    def _load_assets(self):
        # 1. Load Scaler
        if os.path.exists(self.scaler_path):
            try:
                self.scaler = joblib.load(self.scaler_path)
            except Exception as e:
                logger.error(f"Failed to load scaler: {str(e)}")

        # 2. Load Threshold
        if os.path.exists(self.threshold_path):
            try:
                data = joblib.load(self.threshold_path)
                self.threshold = data.get("reconstruction_threshold", 0.01)
            except Exception as e:
                logger.error(f"Failed to load threshold: {str(e)}")

        # 3. Load Model
        if os.path.exists(self.model_path):
            try:
                self.model = AutoencoderModel(input_dim=len(FEATURE_COLUMNS))
                self.model.load_state_dict(torch.load(self.model_path, map_location=torch.device('cpu')))
                self.model.eval()
                logger.info(f"Autoencoder model loaded from {self.model_path}")
            except Exception as e:
                logger.error(f"Failed to load Autoencoder model: {str(e)}")
                self.model = None

    async def run(self, input_data: Dict[str, Any]) -> ToolResult:
        if self.model is None or self.scaler is None:
            return ToolResult(
                score=0.5,
                is_anomaly=False,
                raw_output={"error": "model_not_ready"},
                confidence=0.0
            )

        try:
            # 1. Extract and scale features
            features = []
            for col in FEATURE_COLUMNS:
                val = input_data.get(col)
                if col == "is_weekend":
                    val = 1 if val else 0
                if val is None:
                    val = 0
                features.append(float(val))

            X = np.array([features])
            X_scaled = self.scaler.transform(X)
            X_tensor = torch.FloatTensor(X_scaled)

            # 2. Forward pass
            with torch.no_grad():
                reconstructed = self.model(X_tensor)
                # Compute MSE
                mse = torch.mean((X_tensor - reconstructed)**2).item()

            # 3. Normalize score
            # score = 1.0 if mse >= 2*threshold, 0.0 if mse=0
            normalized_score = min(mse / (self.threshold * 2), 1.0)
            is_anomaly = mse > self.threshold

            return ToolResult(
                score=float(normalized_score),
                is_anomaly=bool(is_anomaly),
                raw_output={
                    "mse": float(mse),
                    "threshold": float(self.threshold)
                },
                confidence=0.8
            )

        except Exception as e:
            logger.error(f"Autoencoder inference failed: {str(e)}")
            return ToolResult(
                score=0.5,
                is_anomaly=False,
                raw_output={"error": str(e)},
                confidence=0.0
            )
