from sqlalchemy import Column, String, Text, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.infrastructure.database.session import Base
from pgvector.sqlalchemy import Vector

class RemediationPlaybook(Base):
    __tablename__ = "remediation_playbooks"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    anomaly_type = Column(String(255), nullable=False) # e.g. "Vendor Billing Spike"
    description = Column(Text, nullable=False)
    steps = Column(JSONB, nullable=False) # List of actions
    embedding = Column(Vector(384), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
