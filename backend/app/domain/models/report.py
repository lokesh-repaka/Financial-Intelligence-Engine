from sqlalchemy import Column, String, Numeric, DateTime, ForeignKey, Integer, Date, func, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
import uuid
from app.infrastructure.database.session import Base

class Report(Base):
    __tablename__ = "reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    report_date = Column(Date, nullable=False)
    report_type = Column(String(20), nullable=False) # 'daily' / 'weekly' / 'impact'
    total_transactions = Column(Integer, nullable=False, default=0)
    high_risk_count = Column(Integer, nullable=False, default=0)
    medium_risk_count = Column(Integer, nullable=False, default=0)
    low_risk_count = Column(Integer, nullable=False, default=0)
    total_risk_amount = Column(Numeric(18, 4), nullable=False, default=0)
    data = Column(JSONB, nullable=True) # Stores the full schema-compliant JSON
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    tenant = relationship("Tenant")

    __table_args__ = (
        Index("idx_reports_date", "report_date"),
        Index("idx_reports_tenant_type_date", "tenant_id", "report_type", "report_date"),
    )
