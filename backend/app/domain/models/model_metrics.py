from sqlalchemy import Column, String, Numeric, DateTime, ForeignKey, func, Integer, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.infrastructure.database.session import Base

class ModelMetrics(Base):
    __tablename__ = "model_metrics"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    model_name = Column(String(255), nullable=False) # e.g. "prophet_trend", "isolation_forest"
    
    # Metrics calculated from user feedback (GAP-6)
    precision = Column(Numeric(4, 3), default=0.800) # True Positives / (TP + FP)
    recall = Column(Numeric(4, 3), default=0.800)
    f1_score = Column(Numeric(4, 3), default=0.800)
    
    total_predictions = Column(Integer, default=0)
    true_positives = Column(Integer, default=0)
    false_positives = Column(Integer, default=0)
    
    last_updated = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("tenant_id", "model_name", name="uq_tenant_model_metrics"),
    )
