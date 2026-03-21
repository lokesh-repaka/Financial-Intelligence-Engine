from sqlalchemy import Column, String, Numeric, DateTime, ForeignKey, func, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.types import UserDefinedType
import uuid
from app.infrastructure.database.session import Base

class Vector(UserDefinedType):
    def get_col_spec(self, **kw):
        return "VECTOR(1536)"

    def bind_processor(self, dialect):
        def process(value):
            if value is None:
                return None
            # asyncpg expects a string format for vector if not registered: "[1,2,3]"
            return str(value)
        return process

    def result_processor(self, dialect, coltype):
        def process(value):
            if value is None:
                return None
            # value will be a string like "[0.1,0.2,...]"
            if isinstance(value, str):
                return [float(x) for x in value.strip('[]').split(',')]
            return value
        return process

class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    transaction_id = Column(String(255), nullable=False) # ID from external system
    amount = Column(Numeric(18, 4), nullable=False)
    date = Column(DateTime(timezone=True), nullable=False)
    user_id = Column(String(255), nullable=False)
    account_id = Column(String(255), nullable=False)
    vendor_id = Column(String(255), nullable=False)
    transaction_type = Column(String(100), nullable=False)
    mapped_data = Column(JSONB, nullable=True) # stores raw LLM mapping info
    raw_csv_row = Column(JSONB, nullable=True) # stores original CSV row data
    
    # ENH-02: pgvector column for semantic search
    embedding = Column(Vector, nullable=True)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    tenant = relationship("Tenant")

    # Composite index for uniqueness per tenant
    __table_args__ = (
        Index("idx_txn_tenant_ext_id", "tenant_id", "transaction_id", unique=True),
        Index("idx_transactions_user_id", "user_id"),
        Index("idx_transactions_date", "date"),
        Index("idx_transactions_account_id", "account_id"),
    )
