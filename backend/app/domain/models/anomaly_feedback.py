from sqlalchemy import Column, String, DateTime, ForeignKey, Boolean, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import uuid
from app.infrastructure.database.session import Base

class AnomalyFeedback(Base):
    __tablename__ = "anomaly_feedback"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    anomaly_id = Column(UUID(as_uuid=True), ForeignKey("anomalies.id"), unique=True, nullable=False)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    feedback_type = Column(String(20), nullable=False) # 'TRUE_POSITIVE', 'FALSE_POSITIVE'
    comment = Column(Text, nullable=True)
    is_processed = Column(Boolean, default=False) # Has it been used in a retraining run?
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    anomaly = relationship("Anomaly", backref="feedback")
    tenant = relationship("Tenant")
