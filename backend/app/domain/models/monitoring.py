from sqlalchemy import Column, String, Float, Boolean, DateTime, JSON, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from app.infrastructure.database.session import Base
from datetime import datetime

class DriftReportModel(Base):
    __tablename__ = "drift_reports"

    id = Column(UUID(as_uuid=True), primary_key=True, index=True)
    tenant_id = Column(UUID(as_uuid=True), index=True)
    report_date = Column(DateTime, default=datetime.utcnow)
    overall_drift_detected = Column(Boolean, default=False)
    drifted_features = Column(JSON) # List[str]
    feature_drift_scores = Column(JSON) # Dict[str, float]
    prediction_drift_score = Column(Float)
    report_path = Column(String)
    recommendation = Column(String)
