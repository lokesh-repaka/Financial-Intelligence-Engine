"""
After training, register all newly trained models in MLflow Model Registry.
Run automatically at end of training pipeline.

Usage: python ml_training/register_models.py --stage Staging
"""
import mlflow
import argparse
import os
import sys

# Add backend to path
sys.path.insert(0, os.path.realpath(os.path.join(os.path.dirname(__file__), "..")))
from app.config import settings

def register_latest_run(model_name: str, registered_name: str, stage: str):
    client = mlflow.tracking.MlflowClient()
    
    # Get the experiment ID
    experiment = client.get_experiment_by_name(settings.MLFLOW_EXPERIMENT_NAME)
    if not experiment:
        print(f"Experiment {settings.MLFLOW_EXPERIMENT_NAME} not found.")
        return

    # Get the most recent completed run for this model
    # Note: Our training scripts already log with registered_model_name, 
    # but this script ensures they are transitioned to the correct stage.
    
    runs = client.search_runs(
        experiment_ids=[experiment.experiment_id],
        filter_string=f"tags.mlflow.runName LIKE '%{model_name}%' OR tags.model_name = '{model_name}'",
        order_by=["start_time DESC"],
        max_results=1
    )
    
    if not runs:
        print(f"No runs found for model {model_name}")
        return
        
    latest_run = runs[0]
    run_id = latest_run.info.run_id
    
    # Check if already registered (training scripts usually do this)
    # If not, register it
    try:
        model_version = client.create_model_version(
            name=registered_name,
            source=f"runs:/{run_id}/{model_name}_model",
            run_id=run_id
        )
    except Exception as e:
        # Might already be registered by the training script
        versions = client.get_latest_versions(registered_name, stages=["None"])
        model_version = next((v for v in versions if v.run_id == run_id), None)
        if not model_version:
            print(f"Could not find or create model version for {registered_name}: {e}")
            return

    # Set stage
    client.transition_model_version_stage(
        name=registered_name,
        version=model_version.version,
        stage=stage,
        archive_existing_versions=False
    )
    print(f"Registered {registered_name} v{model_version.version} from run {run_id} as {stage}")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", default="Staging", help="Stage to register models in (Staging, Production)")
    args = parser.parse_args()

    mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
    
    models = [
        ("isolation_forest", "IsolationForest"),
        ("autoencoder", "Autoencoder"),
        ("lstm", "LSTMForecaster")
    ]
    
    for model_key, reg_name in models:
        try:
            register_latest_run(model_key, reg_name, args.stage)
        except Exception as e:
            print(f"Failed to register {reg_name}: {e}")

if __name__ == "__main__":
    main()
