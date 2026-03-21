from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

class DailyReport(BaseModel):
    report_date: date
    total_transactions: int
    high_risk_count: int
    medium_risk_count: int
    low_risk_count: int
    total_risk_amount: Decimal
    top_risky_users: List[Dict[str, Any]]
    top_risky_vendors: List[Dict[str, Any]]
    ai_summary: Optional[str] = None

class WeeklyReport(BaseModel):
    week_start: date
    week_end: date
    daily_breakdown: List[DailyReport]
    week_over_week_change: float
    repeated_offenders: List[Dict[str, Any]]
    highest_risk_day: date
    total_amount_at_risk: Decimal
    ai_summary: Optional[str] = None

class ImpactReport(BaseModel):
    period_start: date
    period_end: date
    total_transactions: int
    total_amount_processed: Decimal
    total_amount_at_risk: Decimal
    risk_percentage: float
    breakdown_by_type: Dict[str, Decimal]
    top_10_anomalies: List[Dict[str, Any]]
