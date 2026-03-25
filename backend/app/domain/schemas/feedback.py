from pydantic import BaseModel, ConfigDict
from uuid import UUID
from typing import Optional
from datetime import datetime

class FeedbackCreate(BaseModel):
    anomaly_id: UUID
    feedback_type: str # "true_positive", "false_positive", "escalated"
    comment: Optional[str] = None

class FeedbackRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    anomaly_id: UUID
    tenant_id: UUID
    feedback_type: str
    comment: Optional[str]
    is_processed: bool
    created_at: datetime
