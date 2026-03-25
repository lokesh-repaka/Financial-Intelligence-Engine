import os
import logging
import pandas as pd
import uuid
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional
from uuid import UUID
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from evidently.report import Report
from evidently.metric_preset import DataDriftPreset, TargetDriftPreset
from evidently.metrics import *

from app.core.interfaces.repo_interface import ITransactionRepo, IFeatureRepo, IAnomalyRepo
from app.core.ml.constants import FEATURE_COLUMNS
from app.domain.models.monitoring import DriftReportModel

logger = logging.getLogger(__name__)

class DriftReport(BaseModel):
    id: Optional[UUID] = None
    report_date: datetime
    overall_drift_detected: bool
    drifted_features: List[str]
    feature_drift_scores: Dict[str, float]
    prediction_drift_score: float
    report_path: Optional[str] = None
    recommendation: str

class DriftMonitoringService:
    def __init__(
        self, 
        db: AsyncSession,
        txn_repo: ITransactionRepo, 
        feature_repo: IFeatureRepo, 
        anomaly_repo: IAnomalyRepo,
        project_root: str = "backend"
    ):
        self.db = db
        self.txn_repo = txn_repo
        self.feature_repo = feature_repo
        self.anomaly_repo = anomaly_repo
        self.report_dir = os.path.join(os.path.abspath(project_root), "reports", "drift")
        os.makedirs(self.report_dir, exist_ok=True)

    async def get_history(self, tenant_id: UUID, limit: int = 10) -> List[DriftReport]:
        query = (
            select(DriftReportModel)
            .where(DriftReportModel.tenant_id == tenant_id)
            .order_by(desc(DriftReportModel.report_date))
            .limit(limit)
        )
        result = await self.db.execute(query)
        rows = result.scalars().all()
        return [DriftReport(
            id=row.id,
            report_date=row.report_date,
            overall_drift_detected=row.overall_drift_detected,
            drifted_features=row.drifted_features,
            feature_drift_scores=row.feature_drift_scores,
            prediction_drift_score=row.prediction_drift_score,
            report_path=row.report_path,
            recommendation=row.recommendation
        ) for row in rows]

    async def run_drift_report(self, tenant_id: UUID, window_days: int = 7) -> DriftReport:
        """
        Compares current production data against a reference baseline.
        """
        try:
            all_txns = await self.txn_repo.get_by_tenant(tenant_id, {})
            if len(all_txns) < 50:
                return self._empty_report("Insufficient data for drift analysis (min 50 transactions required)")

            all_txns.sort(key=lambda x: x.date)
            df = await self._build_monitoring_dataframe(all_txns)
            
            if df.empty or len(df) < 20:
                return self._empty_report("Insufficient featured data for drift analysis")

            split_idx = int(len(df) * 0.7)
            reference_df = df.iloc[:split_idx]
            current_df = df.iloc[split_idx:]

            data_drift_report = Report(metrics=[DataDriftPreset()])
            data_drift_report.run(reference_data=reference_df[FEATURE_COLUMNS], current_data=current_df[FEATURE_COLUMNS])
            
            target_drift_report = Report(metrics=[TargetDriftPreset()])
            target_drift_report.run(
                reference_data=reference_df[["hybrid_score"]], 
                current_data=current_df[["hybrid_score"]]
            )

            report_id = uuid.uuid4()
            report_filename = f"drift_{tenant_id}_{report_id}.html"
            report_path = os.path.join(self.report_dir, report_filename)
            data_drift_report.save_html(report_path)

            drift_results = data_drift_report.as_dict()
            metrics = drift_results["metrics"][0]["result"]
            
            feature_drift_scores = {}
            drifted_features = []
            for feature in FEATURE_COLUMNS:
                if feature in metrics["drift_by_columns"]:
                    score = metrics["drift_by_columns"][feature]["drift_score"]
                    feature_drift_scores[feature] = round(score, 4)
                    if metrics["drift_by_columns"][feature]["drift_detected"]:
                        drifted_features.append(feature)

            target_results = target_drift_report.as_dict()
            prediction_drift_score = target_results["metrics"][0]["result"]["drift_by_columns"]["hybrid_score"]["drift_score"]

            overall_drift = metrics["dataset_drift"]
            
            recommendation = "No action required."
            if overall_drift or prediction_drift_score > 0.1:
                recommendation = "Data drift detected. Consider reviewing model performance or triggering retraining."

            # Save to DB
            db_report = DriftReportModel(
                id=report_id,
                tenant_id=tenant_id,
                report_date=datetime.utcnow(),
                overall_drift_detected=overall_drift,
                drifted_features=drifted_features,
                feature_drift_scores=feature_drift_scores,
                prediction_drift_score=round(prediction_drift_score, 4),
                report_path=report_filename, # Store filename only for security
                recommendation=recommendation
            )
            self.db.add(db_report)
            await self.db.commit()

            return DriftReport(
                id=report_id,
                report_date=db_report.report_date,
                overall_drift_detected=overall_drift,
                drifted_features=drifted_features,
                feature_drift_scores=feature_drift_scores,
                prediction_drift_score=round(prediction_drift_score, 4),
                report_path=report_filename,
                recommendation=recommendation
            )

        except Exception as e:
            logger.error(f"Drift monitoring failed: {str(e)}")
            return self._empty_report(f"System error: {str(e)}")

    async def _build_monitoring_dataframe(self, transactions) -> pd.DataFrame:
        data = []
        for txn in transactions:
            anomaly = await self.anomaly_repo.get_by_transaction_id(txn.id)
            if not anomaly: continue
            
            feat = await self.feature_repo.get_by_transaction_id(txn.id)
            if not feat: continue
            
            row = {col: getattr(feat, col, 0.0) for col in FEATURE_COLUMNS}
            row["hybrid_score"] = float(anomaly.hybrid_score)
            row["amount"] = float(txn.amount)
            data.append(row)
            
        return pd.DataFrame(data)

    def _empty_report(self, reason: str) -> DriftReport:
        return DriftReport(
            report_date=datetime.now(),
            overall_drift_detected=False,
            drifted_features=[],
            feature_drift_scores={},
            prediction_drift_score=0.0,
            recommendation=reason
        )
