from sqlalchemy import Column, Numeric, Integer, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.infrastructure.database.session import Base

class TenantConfig(Base):
    __tablename__ = "tenant_configs"

    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), primary_key=True)
    materiality_threshold = Column(Numeric(18, 2), default=500.00)
    
    # Updated weights for all 5 engines (BUG-03)
    rule_weight = Column(Numeric(3, 2), default=0.3)
    stat_weight = Column(Numeric(3, 2), default=0.15)
    if_weight = Column(Numeric(3, 2), default=0.15)
    ae_weight = Column(Numeric(3, 2), default=0.2)
    lstm_weight = Column(Numeric(3, 2), default=0.2)
    
    high_score_min = Column(Integer, default=70)
    medium_score_min = Column(Integer, default=40)

    tenant = relationship("Tenant")
