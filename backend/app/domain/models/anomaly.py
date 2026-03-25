from sqlalchemy import Column, String, Numeric, DateTime, ForeignKey, Boolean, Text, CheckConstraint, Index, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
import uuid
from app.infrastructure.database.session import Base

class Anomaly(Base):
    __tablename__ = "anomalies"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    transaction_id = Column(UUID(as_uuid=True), ForeignKey("transactions.id"), unique=True, nullable=False)
    rule_score = Column(Numeric(5, 2), nullable=True)
    stat_score = Column(Numeric(5, 2), nullable=True)
    ml_score = Column(Numeric(5, 2), nullable=True)
    hybrid_score = Column(Numeric(5, 2), nullable=False)
    risk_level = Column(String(10), nullable=False) # CHECK IN ('Low', 'Medium', 'High')
    agent_narrative = Column(Text, nullable=True)
    confidence = Column(Numeric(4, 3), nullable=False) # CHECK 0-1
    confidence_breakdown = Column(JSONB, nullable=True) # Factor scores
    tools_used = Column(JSONB, nullable=True) # list of tool names
    evidence_refs = Column(JSONB, nullable=True) # list of contract chunks/refs
    remediation = Column(Text, nullable=True) # remediation steps from Solver RAG
    is_flagged = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    transaction = relationship("Transaction")

    __table_args__ = (
        CheckConstraint("risk_level IN ('Low', 'Medium', 'High')", name="check_risk_level"),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="check_confidence_range"),
        Index("idx_anomalies_risk_level", "risk_level"),
        Index("idx_anomalies_hybrid_score", "hybrid_score"),
    )
