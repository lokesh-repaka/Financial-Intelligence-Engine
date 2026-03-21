from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from decimal import Decimal
from datetime import datetime
from uuid import UUID

class RiskTrendPoint(BaseModel):
    date: str
    high: int
    medium: int
    low: int

class DashboardOverview(BaseModel):
    total_transactions: int
    total_analyzed: int
    high_risk_count: int
    medium_risk_count: int
    low_risk_count: int
    high_risk_amount: Decimal
    medium_risk_amount: Decimal
    low_risk_amount: Decimal
    avg_hybrid_score: float
    risk_trend: List[RiskTrendPoint]

class HistogramBucket(BaseModel):
    range_start: int
    range_end: int
    count: int

class RiskDistribution(BaseModel):
    histogram: List[HistogramBucket]
    percentiles: Dict[str, float]

class TopRiskyItem(BaseModel):
    entity_id: str
    transaction_count: int
    avg_score: float
    total_amount: Decimal
    high_risk_count: int

class AnomalyListItem(BaseModel):
    id: UUID
    transaction_id: UUID
    amount: Decimal
    date: datetime
    user_id: str
    vendor_id: str
    hybrid_score: float
    risk_level: str
    rule_score: float
    stat_score: float
    ml_score: float
    confidence: float
    is_flagged: bool

class AgentLogItem(BaseModel):
    step_type: str
    content: str
    created_at: datetime

class AnomalyDetail(BaseModel):
    anomaly: AnomalyListItem
    transaction: Dict[str, Any] # simplified for now
    features: Dict[str, Any]
    agent_narrative: Optional[str]
    tools_used: Any
    agent_thoughts: List[AgentLogItem]
