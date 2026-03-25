import torch
import numpy as np
import joblib
import os
import mlflow.pytorch
from typing import Dict, Any, Optional
from app.core.interfaces.tool_interface import ITool, ToolResult
from app.core.ml.constants import FEATURE_COLUMNS
from app.core.ml.autoencoder_model import AutoencoderModel
import logging

from uuid import UUID
from app.core.ml.model_registry import model_registry
from app.core.interfaces.agent_interface import AgentContext

logger = logging.getLogger(__name__)

class AutoencoderTool(ITool):
    def __init__(self, model_path: str = None, scaler_path: str = None, threshold_path: str = None, model_uri: str = None):
        self.model_path = model_path
        self.scaler_path = scaler_path
        self.threshold_path = threshold_path
        self.model_uri = model_uri
        self._asset_cache: Dict[str, Dict[str, Any]] = {} # tenant_id -> {model, scaler, threshold}
        self._override_path: Optional[str] = None

    @property
    def name(self) -> str:
        return "autoencoder"

    @property
    def description(self) -> str:
        return "Deep learning model that detects anomalies based on reconstruction error. Effective for subtle behavioral outliers."

    def set_model_path(self, path: str):
        """Set a specific model file path to use for inference."""
        self._override_path = path
        self._asset_cache.clear()

    def _get_assets(self, tenant_id: UUID):
        # 0. Check for override path
        if self._override_path:
            dir_path = os.path.dirname(self._override_path)
            m_path = self._override_path
            s_path = os.path.join(dir_path, "scaler.joblib")
            t_path = os.path.join(dir_path, "threshold.joblib")
            
            if os.path.exists(m_path) and os.path.exists(s_path):
                try:
                    scaler = joblib.load(s_path)
                    threshold = 0.01
                    if os.path.exists(t_path):
                        t_data = joblib.load(t_path)
                        # The threshold.joblib might contain a dict
                        if isinstance(t_data, dict):
                            threshold = t_data.get("reconstruction_threshold", 0.01)
                        else:
                            threshold = t_data
                    
                    model = AutoencoderModel(input_dim=len(FEATURE_COLUMNS))
                    model.load_state_dict(torch.load(m_path, map_location=torch.device('cpu')))
                    model.eval()
                    
                    logger.info(f"Autoencoder assets loaded from override: {m_path}")
                    return {"model": model, "scaler": scaler, "threshold": threshold}
                except Exception as e:
                    logger.error(f"Failed to load Autoencoder from override {m_path}: {e}")

        cache_key = str(tenant_id)
        if cache_key in self._asset_cache:
            return self._asset_cache[cache_key]

        m_path = model_registry.get_model_path(tenant_id, "autoencoder", "autoencoder.pt")
        s_path = model_registry.get_model_path(tenant_id, "autoencoder", "scaler.joblib")
        t_path = model_registry.get_model_path(tenant_id, "autoencoder", "threshold.joblib")

        if os.path.exists(m_path) and os.path.exists(s_path):
            try:
                # Load assets
                scaler = joblib.load(s_path)
                
                threshold = 0.01
                if os.path.exists(t_path):
                    t_data = joblib.load(t_path)
                    if isinstance(t_data, dict):
                        threshold = t_data.get("reconstruction_threshold", 0.01)
                    else:
                        threshold = t_data
                
                model = AutoencoderModel(input_dim=len(FEATURE_COLUMNS))
                model.load_state_dict(torch.load(m_path, map_location=torch.device('cpu')))
                model.eval()
                
                assets = {"model": model, "scaler": scaler, "threshold": threshold}
                self._asset_cache[cache_key] = assets
                logger.info(f"Autoencoder assets loaded for tenant {tenant_id}")
                return assets
            except Exception as e:
                logger.error(f"Failed to load Autoencoder assets for {tenant_id}: {str(e)}")
        
        return None

    def clear_cache(self, tenant_id: Optional[UUID] = None):
        if tenant_id:
            self._asset_cache.pop(str(tenant_id), None)
        else:
            self._asset_cache.clear()

    async def run(self, input_data: Dict[str, Any]) -> ToolResult:
        tenant_id = None
        if "context" in input_data and isinstance(input_data["context"], AgentContext):
            tenant_id = input_data["context"].tenant_id
        
        if not tenant_id:
            tenant_id = UUID("00000000-0000-0000-0000-000000000000")

        assets = self._get_assets(tenant_id)
        if assets is None:
            return ToolResult(
                score=0.5,
                is_anomaly=False,
                raw_output={"error": "model_not_found"},
                confidence=0.0
            )

        model = assets["model"]
        scaler = assets["scaler"]
        threshold = assets["threshold"]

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
            X_scaled = scaler.transform(X)
            X_tensor = torch.FloatTensor(X_scaled)

            # 2. Forward pass
            with torch.no_grad():
                reconstructed = model(X_tensor)
                # Compute MSE
                mse = torch.mean((X_tensor - reconstructed)**2).item()

            # 3. Normalize score
            # score = 1.0 if mse >= 2*threshold, 0.0 if mse=0
            normalized_score = min(mse / (threshold * 2), 1.0)
            is_anomaly = mse > threshold

            return ToolResult(
                score=float(normalized_score),
                is_anomaly=bool(is_anomaly),
                raw_output={
                    "mse": float(mse),
                    "threshold": float(threshold)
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
