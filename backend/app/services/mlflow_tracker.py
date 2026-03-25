import mlflow
import os
import logging
from typing import Dict, Any
from app.config import settings

logger = logging.getLogger(__name__)

class MLflowTracker:
    def __init__(self, experiment_name: str = "FinanceAnomalyDetection"):
        # Setup tracking URI (local file or server)
        # Using local sqlite db for tracking metadata
        os.makedirs("mlflow_data", exist_ok=True)
        tracking_uri = "sqlite:///mlflow_data/mlflow.db"
        mlflow.set_tracking_uri(tracking_uri)
        mlflow.set_experiment(experiment_name)

    def log_metrics(self, metrics: Dict[str, float], step: int = None):
        """Log multiple metrics to the active MLflow run."""
        try:
            if not mlflow.active_run():
                mlflow.start_run()
            mlflow.log_metrics(metrics, step=step)
        except Exception as e:
            logger.error(f"MLflow logging metrics failed: {e}")

    def log_params(self, params: Dict[str, Any]):
        """Log hyperparameters or configuration."""
        try:
            if not mlflow.active_run():
                mlflow.start_run()
            mlflow.log_params(params)
        except Exception as e:
            logger.error(f"MLflow logging params failed: {e}")

    def end_run(self):
        if mlflow.active_run():
            mlflow.end_run()
