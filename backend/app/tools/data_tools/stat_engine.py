from typing import Dict, Any
from app.core.interfaces.tool_interface import ITool, ToolResult
from app.config import settings

class StatisticalEngineTool(ITool):
    @property
    def name(self) -> str:
        return "statistical_engine"

    @property
    def description(self) -> str:
        return "Scores a transaction based on how statistically unusual it is for the user (z-score and rolling average deviation)."

    async def run(self, input_data: Dict[str, Any]) -> ToolResult:
        z_score = input_data.get("z_score")
        deviation_ratio = input_data.get("deviation_ratio")
        
        # Z-Score component
        if z_score is None:
            zscore_contrib = 0.0
        elif abs(z_score) >= settings.ZSCORE_HIGH_THRESHOLD:
            zscore_contrib = 0.6
        elif abs(z_score) >= settings.ZSCORE_MEDIUM_THRESHOLD:
            zscore_contrib = 0.3
        else:
            zscore_contrib = 0.0

        # Deviation Ratio component
        if deviation_ratio is None or deviation_ratio <= 1.0:
            deviation_contrib = 0.0
        elif deviation_ratio >= 4.0:
            deviation_contrib = 0.5
        elif deviation_ratio >= settings.DEVIATION_RATIO_THRESHOLD:
            deviation_contrib = 0.3
        else:
            deviation_contrib = 0.1

        # Combined score
        raw_score = (zscore_contrib * 0.6) + (deviation_contrib * 0.4)
        score = min(raw_score, 1.0)
        is_anomaly = score > settings.STAT_ANOMALY_THRESHOLD
        
        return ToolResult(
            score=score,
            is_anomaly=is_anomaly,
            raw_output={
                "z_score": z_score,
                "deviation_ratio": deviation_ratio,
                "zscore_contrib": zscore_contrib,
                "deviation_contrib": deviation_contrib
            },
            confidence=0.85 # Statistical inference is robust but not perfect
        )
