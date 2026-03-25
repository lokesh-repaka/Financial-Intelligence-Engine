from sqlalchemy import Column, String, Text, DateTime, ForeignKey, func, Numeric
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.infrastructure.database.session import Base
from pgvector.sqlalchemy import Vector

class Contract(Base):
    __tablename__ = "contracts"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    vendor_id = Column(String(255), nullable=True)
    title = Column(String(512), nullable=False)
    raw_text = Column(Text, nullable=False)
    # 384 dimensions for all-MiniLM-L6-v2
    embedding = Column(Vector(384), nullable=True)
    metadata_json = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
