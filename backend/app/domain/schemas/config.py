from pydantic import BaseModel, Field, field_validator
from typing import Dict, Optional
from uuid import UUID

class RiskWeights(BaseModel):
    rule: float = 0.3
    stat: float = 0.15
    isolation_forest: float = 0.15
    autoencoder: float = 0.2
    lstm: float = 0.2

    @field_validator('*')
    @classmethod
    def validate_weights(cls, v):
        if not 0 <= v <= 1:
            raise ValueError("Weight must be between 0 and 1")
        return v

class RiskLevels(BaseModel):
    high_min: int = 70
    medium_min: int = 40

class TenantConfigResponse(BaseModel):
    materiality_threshold: float
    risk_weights: RiskWeights
    risk_levels: RiskLevels

class TenantConfigUpdate(BaseModel):
    materiality_threshold: Optional[float] = None
    risk_weights: Optional[RiskWeights] = None
    risk_levels: Optional[RiskLevels] = None

    @field_validator('risk_weights')
    @classmethod
    def validate_weight_sum(cls, v):
        if v is not None:
            total = v.rule + v.stat + v.isolation_forest + v.autoencoder + v.lstm
            if abs(total - 1.0) > 1e-6:
                raise ValueError(f"Weights must sum to 1.0 (current sum: {total:.2f})")
        return v
