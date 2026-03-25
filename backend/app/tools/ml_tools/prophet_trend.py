import pandas as pd
from prophet import Prophet
from typing import Dict, Any, List
from app.core.interfaces.tool_interface import ITool, ToolResult
import logging
import numpy as np
from datetime import datetime

logger = logging.getLogger(__name__)

class ProphetTrendTool(ITool):
    @property
    def name(self) -> str:
        return "prophet_trend"

    @property
    def description(self) -> str:
        return "Time-series anomaly detection using Facebook Prophet. Detects shifts in billing trends and seasonality."

    async def run(self, input_data: Dict[str, Any]) -> ToolResult:
        """
        Executes Prophet-based trend detection.
        Expects 'history' (list of dicts with 'date' and 'amount') and 'amount' + 'date' for the current transaction.
        """
        # 1. Extract History
        history = input_data.get("pre_fetched_history_prophet", [])
        if not history or len(history) < 5:
            return ToolResult(
                score=0.2,
                is_anomaly=False,
                raw_output={"reason": "insufficient_history"},
                confidence=0.0
            )

        try:
            # 2. Prepare DataFrame for Prophet
            df = pd.DataFrame(history)
            # Prophet requires 'ds' and 'y'
            df = df.rename(columns={"date": "ds", "amount": "y"})
            
            # Ensure proper types and remove timezones
            df['ds'] = pd.to_datetime(df['ds']).dt.tz_localize(None)
            df['y'] = pd.to_numeric(df['y'])

            # 3. Fit Model (Fast for small history)
            m = Prophet(
                yearly_seasonality=False,
                weekly_seasonality=True,
                daily_seasonality=False,
                interval_width=0.95 # 95% confidence interval
            )
            # Suppress prophet logs
            import os
            import sys
            logging.getLogger('prophet').setLevel(logging.ERROR)
            logging.getLogger('cmdstanpy').setLevel(logging.ERROR)

            m.fit(df)

            # 4. Predict for current transaction
            current_date = input_data.get("date")
            if isinstance(current_date, str):
                current_date = datetime.fromisoformat(current_date)
            
            # Remove timezone from current date as well
            if hasattr(current_date, 'tzinfo') and current_date.tzinfo is not None:
                current_date = current_date.replace(tzinfo=None)
            
            future = pd.DataFrame({'ds': [current_date]})
            forecast = m.predict(future)

            # 5. Extract Results
            yhat = forecast['yhat'].iloc[0]
            yhat_lower = forecast['yhat_lower'].iloc[0]
            yhat_upper = forecast['yhat_upper'].iloc[0]
            actual = float(input_data.get("amount", 0))

            # 6. Score
            is_anomaly = actual > yhat_upper or actual < yhat_lower
            
            if is_anomaly:
                # Calculate how far outside the interval
                if actual > yhat_upper:
                    diff = actual - yhat_upper
                    # Scale based on the uncertainty interval width
                    uncertainty = yhat_upper - yhat
                    score = float(np.clip(0.5 + (diff / (uncertainty + 1)), 0.5, 1.0))
                else:
                    diff = yhat_lower - actual
                    uncertainty = yhat - yhat_lower
                    score = float(np.clip(0.5 + (diff / (uncertainty + 1)), 0.5, 1.0))
            else:
                # Within expected range
                score = 0.2

            return ToolResult(
                score=score,
                is_anomaly=is_anomaly,
                raw_output={
                    "yhat": float(yhat),
                    "yhat_lower": float(yhat_lower),
                    "yhat_upper": float(yhat_upper),
                    "actual": actual,
                    "trend_deviation": float(actual - yhat)
                },
                confidence=0.8
            )

        except Exception as e:
            logger.error(f"Prophet inference failed: {str(e)}")
            return ToolResult(
                score=0.5,
                is_anomaly=False,
                raw_output={"error": str(e)},
                confidence=0.0
            )
