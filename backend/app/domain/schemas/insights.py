from pydantic import BaseModel, ConfigDict, Field
from typing import List, Dict, Any, Optional

class InsightsMetrics(BaseModel):
    total_processed: int
    total_anomalies: int
    anomaly_rate_pct: float
    avg_hybrid_score: float
    high_confidence_count: int
    avg_confidence: float
    low_confidence_count: int
    false_positive_risk_pct: float = 0.0

class SignalContribution(BaseModel):
    model_config = ConfigDict(protected_namespaces=())
    rule_avg_score: float
    stat_avg_score: float
    ml_avg_score: float
    rule_pct: float
    stat_pct: float
    ml_pct: float
    rule_anomaly_rate: float
    stat_anomaly_rate: float
    ml_anomaly_rate: float
    model_overlap: Dict[str, float] = Field(default_factory=dict) # e.g. {"IF_AE": 12.5, "AE_LSTM": 18.2}
    top_drivers: List[Dict[str, Any]] = Field(default_factory=list) # e.g. [{"name": "Amount Deviation", "count": 45}]

class ModelAgreementStats(BaseModel):
    all_three_agree: int # High Confidence (All agree)
    two_agree: int      # Medium Confidence (2 agree)
    one_agrees: int     # Low Confidence (ML only / 1 agree)
