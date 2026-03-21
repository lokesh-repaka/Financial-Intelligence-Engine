from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from decimal import Decimal

class FeatureRecord(BaseModel):
    transaction_id: UUID
    z_score: Optional[float] = None
    rolling_avg_30d: Optional[Decimal] = None
    deviation_ratio: Optional[float] = None
    user_avg_amount: Optional[Decimal] = None
    user_std_amount: Optional[Decimal] = None
    amount_vs_user_avg: Optional[float] = None
    amount_vs_vendor_avg: Optional[float] = None
    amount_vs_account_avg: Optional[float] = None
    day_of_week: int             # 0=Monday, 6=Sunday
    hour_of_day: int             # 0–23
    is_weekend: bool
    is_month_end: bool
    txn_count_last_24h: Optional[int] = None
    txn_count_last_7d: Optional[int] = None
    freq_ratio: Optional[float] = None

class FeatureRequest(BaseModel):
    tenant_id: UUID
    recompute_all: bool = False
