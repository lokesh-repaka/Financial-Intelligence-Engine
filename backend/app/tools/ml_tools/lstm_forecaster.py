import torch
import numpy as np
import joblib
import os
import mlflow.pytorch
from typing import Dict, Any, List, Optional
from app.core.interfaces.tool_interface import ITool, ToolResult
from app.core.interfaces.repo_interface import ITransactionRepo, IFeatureRepo
from app.core.ml.lstm_model import LSTMForecasterModel
from sqlalchemy import select, and_, desc
from datetime import datetime
import logging

from uuid import UUID
from app.core.ml.model_registry import model_registry
from app.core.interfaces.agent_interface import AgentContext

logger = logging.getLogger(__name__)

class LSTMForecasterTool(ITool):
    def __init__(
        self, 
        model_path: str = None, 
        scaler_path: str = None, 
        threshold_path: str = None,
        model_uri: str = None
    ):
        self.model_path = model_path
        self.scaler_path = scaler_path
        self.threshold_path = threshold_path
        self.model_uri = model_uri
        self._asset_cache: Dict[str, Dict[str, Any]] = {} # tenant_id -> {model, scaler, mae_threshold}
        self.seq_len = 30
        self._override_path: Optional[str] = None

    @property
    def name(self) -> str:
        return "lstm_forecaster"

    @property
    def description(self) -> str:
        return "Time-series model that predicts expected spending patterns. Detects trend-based anomalies by comparing actual vs predicted amounts."

    def set_model_path(self, path: str):
        """Set a specific model file path to use for inference."""
        self._override_path = path
        self._asset_cache.clear()

    def _get_assets(self, tenant_id: UUID):
        # 0. Check for override path
        if self._override_path:
            dir_path = os.path.dirname(self._override_path)
            m_path = self._override_path
            s_path = os.path.join(dir_path, "lstm_scaler.joblib")
            t_path = os.path.join(dir_path, "lstm_metadata.json")
            
            if os.path.exists(m_path) and os.path.exists(s_path):
                try:
                    scaler = joblib.load(s_path)
                    mae_threshold = 100.0
                    if os.path.exists(t_path):
                        import json
                        with open(t_path, 'r') as f:
                            t_data = json.load(f)
                        mae_threshold = t_data.get("training_mae", 100.0)
                    
                    model = LSTMForecasterModel(input_dim=3)
                    model.load_state_dict(torch.load(m_path, map_location=torch.device('cpu')))
                    model.eval()
                    
                    logger.info(f"LSTM assets loaded from override: {m_path}")
                    return {"model": model, "scaler": scaler, "mae_threshold": mae_threshold}
                except Exception as e:
                    logger.error(f"Failed to load LSTM from override {m_path}: {e}")

        cache_key = str(tenant_id)
        if cache_key in self._asset_cache:
            return self._asset_cache[cache_key]

        m_path = model_registry.get_model_path(tenant_id, "lstm", "lstm.pt")
        s_path = model_registry.get_model_path(tenant_id, "lstm", "lstm_scaler.joblib")
        t_path = model_registry.get_model_path(tenant_id, "lstm", "lstm_metadata.json")

        if os.path.exists(m_path) and os.path.exists(s_path):
            try:
                scaler = joblib.load(s_path)
                
                mae_threshold = 100.0
                if os.path.exists(t_path):
                    import json
                    with open(t_path, 'r') as f:
                        t_data = json.load(f)
                    mae_threshold = t_data.get("training_mae", 100.0)
                
                model = LSTMForecasterModel(input_dim=3)
                model.load_state_dict(torch.load(m_path, map_location=torch.device('cpu')))
                model.eval()
                
                assets = {"model": model, "scaler": scaler, "mae_threshold": mae_threshold}
                self._asset_cache[cache_key] = assets
                logger.info(f"LSTM assets loaded for tenant {tenant_id}")
                return assets
            except Exception as e:
                logger.error(f"Failed to load LSTM assets for {tenant_id}: {str(e)}")
        
        return None

    def clear_cache(self, tenant_id: Optional[UUID] = None):
        if tenant_id:
            self._asset_cache.pop(str(tenant_id), None)
        else:
            self._asset_cache.clear()

    async def run(self, input_data: Dict[str, Any]) -> ToolResult:
        """
        input_data should contain: amount, user_id, transaction_id, context
        """
        tenant_id = None
        if "context" in input_data and isinstance(input_data["context"], AgentContext):
            tenant_id = input_data["context"].tenant_id
        
        if not tenant_id:
            tenant_id = input_data.get("tenant_id") # Backward compatibility
            
        if not tenant_id:
            tenant_id = UUID("00000000-0000-0000-0000-000000000000")

        assets = self._get_assets(tenant_id)
        if assets is None:
            return ToolResult(score=0.5, is_anomaly=False, raw_output={"error": "model_not_found"}, confidence=0.0)

        model = assets["model"]
        scaler = assets["scaler"]
        mae_threshold = assets["mae_threshold"]

        user_id = input_data.get("user_id")
        current_amount = float(input_data.get("amount", 0))

        if not user_id:
            return ToolResult(score=0.0, is_anomaly=False, raw_output={"error": "user_id_required"}, confidence=0.0)

        try:
            # 1. Fetch historical sequence (last 30 transactions for this user)
            history = input_data.get("pre_fetched_history")
            if history is None:
                history = await self._fetch_user_history(user_id, tenant_id)
            
            if len(history) < self.seq_len:
                return ToolResult(
                    score=0.0, 
                    is_anomaly=False, 
                    raw_output={"reason": "insufficient_history", "count": len(history)}, 
                    confidence=0.5
                )

            # 2. Build sequence tensor
            # history is sorted oldest -> newest
            X_raw = np.array([[h["amount"], h["day_of_week"], h["txn_count_last_24h"]] for h in history])
            
            # 3. Scale and Predict
            X_scaled = scaler.transform(X_raw)
            X_tensor = torch.FloatTensor(X_scaled).unsqueeze(0) # (1, seq_len, 3)

            with torch.no_grad():
                predicted_amount_scaled = model(X_tensor).item()
                # Inverse scale only the amount column (col 0)
                dummy = np.zeros((1, 3))
                dummy[0, 0] = predicted_amount_scaled
                predicted_amount = scaler.inverse_transform(dummy)[0, 0]

            # 4. Compute error
            abs_error = abs(current_amount - predicted_amount)
            
            # Anomaly if error > 2 * training_mae
            # Score 1.0 if error >= 4 * threshold
            normalized_score = min(abs_error / (mae_threshold * 4), 1.0)
            is_anomaly = abs_error > (mae_threshold * 2)

            return ToolResult(
                score=float(normalized_score),
                is_anomaly=bool(is_anomaly),
                raw_output={
                    "predicted_amount": round(float(predicted_amount), 2),
                    "actual_amount": round(current_amount, 2),
                    "abs_error": round(float(abs_error), 2),
                    "threshold": float(mae_threshold)
                },
                confidence=0.75
            )

        except Exception as e:
            logger.error(f"LSTM inference failed: {str(e)}")
            return ToolResult(score=0.5, is_anomaly=False, raw_output={"error": str(e)}, confidence=0.0)

    async def _fetch_user_history(self, user_id: str, tenant_id: Any) -> List[Dict[str, Any]]:
        from app.domain.models.transaction import Transaction
        from app.domain.models.feature import Feature
        from sqlalchemy import select
        from app.infrastructure.database.session import AsyncSessionLocal
        
        async with AsyncSessionLocal() as session:
            query = (
                select(Transaction.amount, Feature.day_of_week, Feature.txn_count_last_24h)
                .join(Feature, Transaction.id == Feature.transaction_id)
                .where(Transaction.user_id == user_id)
                .where(Transaction.tenant_id == tenant_id)
                .order_by(desc(Transaction.date))
                .limit(self.seq_len)
            )
            result = await session.execute(query)
            rows = result.all()
            
            # Return in chronological order (oldest first)
            return [{"amount": float(r[0]), "day_of_week": r[1], "txn_count_last_24h": r[2] or 0} for r in reversed(rows)]
