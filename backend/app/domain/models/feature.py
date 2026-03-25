from sqlalchemy import Column, Numeric, DateTime, ForeignKey, Integer, Boolean, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.infrastructure.database.session import Base

class Feature(Base):
    __tablename__ = "features"

    transaction_id = Column(UUID(as_uuid=True), ForeignKey("transactions.id"), primary_key=True)
    z_score = Column(Numeric(8, 4), nullable=True)
    rolling_avg_30d = Column(Numeric(18, 4), nullable=True)
    deviation_ratio = Column(Numeric(8, 4), nullable=True)
    user_avg_amount = Column(Numeric(18, 4), nullable=True)
    user_std_amount = Column(Numeric(18, 4), nullable=True)
    amount_vs_user_avg = Column(Numeric(8, 4), nullable=True)
    amount_vs_vendor_avg = Column(Numeric(8, 4), nullable=True)
    amount_vs_account_avg = Column(Numeric(8, 4), nullable=True)
    day_of_week = Column(Integer, nullable=False) # 0-6
    hour_of_day = Column(Integer, nullable=False) # 0-23
    is_weekend = Column(Boolean, nullable=False)
    is_month_end = Column(Boolean, nullable=False)
    txn_count_last_24h = Column(Integer, nullable=True)
    txn_count_last_7d = Column(Integer, nullable=True)
    freq_ratio = Column(Numeric(8, 4), nullable=True)
    vendor_cluster_id = Column(Integer, nullable=True)
    peer_distance_score = Column(Numeric(8, 4), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    transaction = relationship("Transaction")
