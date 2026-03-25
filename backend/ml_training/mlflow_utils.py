import mlflow
import os
import subprocess
import hashlib
from datetime import datetime
from app.config import settings

def create_data_snapshot(data_path: str) -> str:
    """Create DVC snapshot and return the data hash for MLflow logging."""
    if not os.path.exists(data_path):
        return "none"

    # Track the CSV with DVC
    subprocess.run(["dvc", "add", data_path], capture_output=True)
    
    # Get MD5 hash of current data file for MLflow
    hasher = hashlib.md5()
    with open(data_path, 'rb') as f:
        buf = f.read()
        hasher.update(buf)
    return hasher.hexdigest()

class MLflowRun:
    """
    Context manager that sets up MLflow tracking for a training run.
    """
    def __init__(self, model_name: str, tags: dict = None):
        self.model_name = model_name
        self.tags = tags or {}
        
        # Configure MLflow
        mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
        mlflow.set_experiment(settings.MLFLOW_EXPERIMENT_NAME)
        
    def __enter__(self):
        self.run = mlflow.start_run(run_name=f"{self.model_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
        mlflow.set_tags(self.tags)
        mlflow.set_tag("model_type", self.model_name)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        mlflow.end_run()

    def log_params(self, params: dict):
        mlflow.log_params(params)

    def log_metrics(self, metrics: dict, step: int = None):
        mlflow.log_metrics(metrics, step=step)

    def log_artifact(self, local_path: str, artifact_path: str = None):
        mlflow.log_artifact(local_path, artifact_path)

    def log_figure(self, fig, filename: str):
        mlflow.log_figure(fig, filename)

    def log_model(self, model, flavor: str, artifact_path: str, registered_model_name: str = None):
        """
        Logs a model using the specified MLflow flavor.
        """
        if flavor == "sklearn":
            import mlflow.sklearn
            mlflow.sklearn.log_model(sk_model=model, artifact_path=artifact_path, registered_model_name=registered_model_name)
        elif flavor == "pytorch":
            import mlflow.pytorch
            mlflow.pytorch.log_model(pytorch_model=model, artifact_path=artifact_path, registered_model_name=registered_model_name)
        else:
            raise ValueError(f"Unsupported MLflow flavor: {flavor}")
