import torch
import numpy as np
import joblib
import os
from typing import Dict, Any, List
from app.core.interfaces.tool_interface import ITool, ToolResult
from app.core.interfaces.repo_interface import ITransactionRepo, IFeatureRepo
from app.core.ml.lstm_model import LSTMForecasterModel
from sqlalchemy import select, and_, desc
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class LSTMForecasterTool(ITool):
    def __init__(
        self, 
        model_path: str, 
        scaler_path: str, 
        threshold_path: str
    ):
        self.model_path = model_path
        self.scaler_path = scaler_path
        self.threshold_path = threshold_path
        
        self.model = None
        self.scaler = None
        self.mae_threshold = 100.0 # Fallback
        self.seq_len = 30
        
        self._load_assets()

    @property
    def name(self) -> str:
        return "lstm_forecaster"

    @property
    def description(self) -> str:
        return "Time-series model that predicts expected spending patterns. Detects trend-based anomalies by comparing actual vs predicted amounts."

    def _load_assets(self):
        if os.path.exists(self.scaler_path):
            try:
                self.scaler = joblib.load(self.scaler_path)
            except Exception as e:
                logger.error(f"Failed to load LSTM scaler: {str(e)}")

        if os.path.exists(self.threshold_path):
            try:
                data = joblib.load(self.threshold_path)
                self.mae_threshold = data.get("mae_threshold", 100.0)
            except Exception as e:
                logger.error(f"Failed to load LSTM threshold: {str(e)}")

        if os.path.exists(self.model_path):
            try:
                self.model = LSTMForecasterModel(input_dim=3)
                self.model.load_state_dict(torch.load(self.model_path, map_location=torch.device('cpu')))
                self.model.eval()
                logger.info(f"LSTM model loaded from {self.model_path}")
            except Exception as e:
                logger.error(f"Failed to load LSTM model: {str(e)}")
                self.model = None

    async def run(self, input_data: Dict[str, Any]) -> ToolResult:
        """
        input_data should contain: amount, user_id, transaction_id, tenant_id
        """
        if self.model is None or self.scaler is None:
            return ToolResult(score=0.5, is_anomaly=False, raw_output={"error": "model_not_ready"}, confidence=0.0)

        user_id = input_data.get("user_id")
        current_amount = float(input_data.get("amount", 0))
        tenant_id = input_data.get("tenant_id")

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
            X_scaled = self.scaler.transform(X_raw)
            X_tensor = torch.FloatTensor(X_scaled).unsqueeze(0) # (1, seq_len, 3)

            with torch.no_grad():
                predicted_amount_scaled = self.model(X_tensor).item()
                # Inverse scale only the amount column (col 0)
                # Helper: predicted is scaled. To get real dollars, we'd need to inverse transform a vector.
                # Simplified: we just compare error in scaled space if threshold is also scaled, 
                # or we inverse transform.
                
                # Let's assume threshold was computed in real dollars for interpretability
                # We need a dummy row to inverse transform
                dummy = np.zeros((1, 3))
                dummy[0, 0] = predicted_amount_scaled
                predicted_amount = self.scaler.inverse_transform(dummy)[0, 0]

            # 4. Compute error
            abs_error = abs(current_amount - predicted_amount)
            
            # Anomaly if error > 2 * training_mae
            # Score 1.0 if error >= 4 * threshold
            normalized_score = min(abs_error / (self.mae_threshold * 4), 1.0)
            is_anomaly = abs_error > (self.mae_threshold * 2)

            return ToolResult(
                score=float(normalized_score),
                is_anomaly=bool(is_anomaly),
                raw_output={
                    "predicted_amount": round(float(predicted_amount), 2),
                    "actual_amount": round(current_amount, 2),
                    "abs_error": round(float(abs_error), 2),
                    "threshold": float(self.mae_threshold)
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
