from sqlalchemy import Column, String, Text, DateTime, ForeignKey, func, Boolean, Enum
from sqlalchemy.dialects.postgresql import UUID
import enum
import uuid
from app.infrastructure.database.session import Base

class FeedbackType(str, enum.Enum):
    TRUE_POSITIVE = "true_positive"
    FALSE_POSITIVE = "false_positive"
    ESCALATED = "escalated"

class AnomalyFeedback(Base):
    __tablename__ = "anomaly_feedback"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    anomaly_id = Column(UUID(as_uuid=True), ForeignKey("anomalies.id"), nullable=False, unique=True)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    
    feedback_type = Column(String(50), nullable=False) # Use string for flexibility or real Enum
    comment = Column(Text, nullable=True)
    is_processed = Column(Boolean, default=False) # Whether it was used for retraining
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
