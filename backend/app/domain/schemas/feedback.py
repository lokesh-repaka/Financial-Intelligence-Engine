from pydantic import BaseModel, ConfigDict
from uuid import UUID
from datetime import datetime
from typing import Optional, Literal

class FeedbackCreate(BaseModel):
    feedback_type: Literal['TRUE_POSITIVE', 'FALSE_POSITIVE']
    comment: Optional[str] = None

class FeedbackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    anomaly_id: UUID
    tenant_id: UUID
    feedback_type: str
    comment: Optional[str]
    is_processed: bool
    created_at: datetime
