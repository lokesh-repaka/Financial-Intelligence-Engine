import asyncio
import pandas as pd
import numpy as np
import joblib
import os
import sys
import time
import json
import mlflow
import sklearn
from sklearn.ensemble import IsolationForest
from sqlalchemy import select, create_engine
from sqlalchemy.orm import Session
from datetime import datetime
import argparse
from uuid import UUID
from typing import Optional

# Add the backend directory to sys.path to allow imports
sys.path.insert(0, os.path.realpath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import settings
from app.domain.models.feature import Feature
from app.domain.models.transaction import Transaction
from ml_training.constants import (
    TABULAR_FEATURE_COLUMNS,
    ISOLATION_FOREST_FILENAME,
    ISOLATION_FOREST_SCALER,
    get_model_file_path,
    get_foundation_file_path,
    get_tenant_artifact_path
)
from app.services.data_validation_service import DataValidationService
from ml_training.mlflow_utils import MLflowRun, create_data_snapshot
from ml_training.evaluation import evaluate_anomaly_detector, inject_synthetic_anomalies

from app.domain.models.anomaly import Anomaly
from app.domain.models.anomaly_feedback import AnomalyFeedback
from sqlalchemy import outerjoin

def train_model(tenant_id: Optional[UUID] = None, is_foundation: bool = False):
    tenant_str = str(tenant_id) if tenant_id else "foundation"
    print(f"Starting Isolation Forest training for: {tenant_str}")
    
    if is_foundation:
        output_dir = get_foundation_file_path("")
        experiment = "foundation-model"
    else:
        output_dir = get_tenant_artifact_path(str(tenant_id))
        experiment = f"tenant-{tenant_id}"
    
    os.makedirs(output_dir, exist_ok=True)
    
    DATA_PATH = "ml_training/data/transactions_training.csv"
    
    with MLflowRun(model_name=f"isolation_forest_{tenant_str}") as run:
        # Log Hyperparameters & Metadata
        params = {
            "tenant_id": tenant_str,
            "n_estimators": 200,
            "contamination": 0.05,
            "random_state": 42,
            "n_jobs": -1,
            "feature_columns": TABULAR_FEATURE_COLUMNS,
            "python_version": sys.version.split()[0],
            "sklearn_version": sklearn.__version__,
            "training_date": datetime.utcnow().isoformat(),
            "data_hash": create_data_snapshot(DATA_PATH) if os.path.exists(DATA_PATH) else "no_data_file"
        }
        run.log_params(params)

        try:
            # Convert asyncpg URL to psycopg2
            sync_url = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
            engine = create_engine(sync_url)
            
            start_time = time.time()
            with Session(engine) as session:
                # Join with Anomaly and AnomalyFeedback to get labels
                query = (
                    select(Feature, Transaction.amount, AnomalyFeedback.feedback_type)
                    .join(Transaction, Feature.transaction_id == Transaction.id)
                    .outerjoin(Anomaly, Transaction.id == Anomaly.transaction_id)
                    .outerjoin(AnomalyFeedback, Anomaly.id == AnomalyFeedback.anomaly_id)
                )
                
                if tenant_id and not is_foundation:
                    query = query.where(Transaction.tenant_id == tenant_id)

                results = session.execute(query).all()
                
                if not results:
                    print(f"No features found for {tenant_str} in database. Skipping training.")
                    return

                data = []
                feedback_counts = {"TRUE_POSITIVE": 0, "FALSE_POSITIVE": 0, "NONE": 0}
                
                for feat, amt, feedback in results:
                    row = {
                        "amount": float(amt),
                        "z_score": feat.z_score,
                        "deviation_ratio": feat.deviation_ratio,
                        "amount_vs_user_avg": feat.amount_vs_user_avg,
                        "txn_count_last_24h": feat.txn_count_last_24h,
                        "freq_ratio": feat.freq_ratio,
                        "day_of_week": feat.day_of_week,
                        "is_weekend": 1 if feat.is_weekend else 0
                    }
                    
                    if feedback == "FALSE_POSITIVE":
                        feedback_counts["FALSE_POSITIVE"] += 1
                        # Strategy: Duplicate False Positives 5 times to force model to see them as "normal/dense"
                        for _ in range(5):
                            data.append(row)
                    elif feedback == "TRUE_POSITIVE":
                        feedback_counts["TRUE_POSITIVE"] += 1
                        # For TRUE_POSITIVE, we keep it as a confirmed outlier
                        data.append(row)
                    else:
                        feedback_counts["NONE"] += 1
                        data.append(row)
                
                print(f"Feedback stats: {feedback_counts}")
                run.log_params({f"feedback_{k}": v for k, v in feedback_counts.items()})
                
                df = pd.DataFrame(data)
                
                # --- DATA VALIDATION ---
                validator = DataValidationService(project_root="backend")
                val_result = validator.validate_training_data(df)
                
                if val_result.severity == "critical":
                    print(f"CRITICAL VALIDATION FAILURE: {val_result.failures}")
                    print("Aborting training due to data quality issues.")
                    return
                
                # Select columns in specific order
                X = df[TABULAR_FEATURE_COLUMNS].copy()
                
                # Handle NaN
                X["txn_count_last_24h"] = X["txn_count_last_24h"].fillna(0)
                for col in ["z_score", "deviation_ratio", "amount_vs_user_avg", "freq_ratio"]:
                    X[col] = X[col].fillna(X[col].median() if not X[col].isna().all() else 0)

                print(f"Training on {len(X)} samples...")
                run.log_params({"training_samples": len(X)})
                
                model = IsolationForest(
                    n_estimators=params["n_estimators"],
                    contamination=params["contamination"],
                    random_state=params["random_state"],
                    n_jobs=params["n_jobs"]
                )
                
                # We also need a scaler for compatibility with the validator
                from sklearn.preprocessing import StandardScaler
                scaler = StandardScaler()
                X_scaled = scaler.fit_transform(X)
                
                model.fit(X_scaled)
                
                training_time = time.time() - start_time
                
                # 1. Basic Metrics
                preds = model.predict(X_scaled)
                anomaly_count = (preds == -1).sum()
                anomaly_rate = anomaly_count / len(X)
                print(f"Detected {anomaly_count} anomalies ({anomaly_rate*100:.2f}%)")
                
                # 2. Synthetic Evaluation
                eval_df, y_true = inject_synthetic_anomalies(X, columns=["amount", "z_score"], contamination=0.05)
                eval_X_scaled = scaler.transform(eval_df)
                y_pred_eval = model.predict(eval_X_scaled)
                eval_metrics = evaluate_anomaly_detector(y_true, y_pred_eval)
                print(f"Synthetic Evaluation: F1={eval_metrics['f1_score']:.2f}, Recall={eval_metrics['recall']:.2f}")

                # Log All Metrics
                run.log_metrics({
                    "training_time_seconds": training_time,
                    "detected_anomaly_count": anomaly_count,
                    "detected_anomaly_rate": anomaly_rate,
                    **eval_metrics
                })
                
                # Save artifacts
                artifact_path = os.path.join(output_dir, ISOLATION_FOREST_FILENAME)
                scaler_path = os.path.join(output_dir, ISOLATION_FOREST_SCALER)
                
                joblib.dump(model, artifact_path)
                joblib.dump(scaler, scaler_path)
                print(f"Model saved to {artifact_path}")
                
                # Save Metadata
                metadata = {
                    "tenant_id": tenant_str,
                    "last_trained": datetime.utcnow().isoformat(),
                    "training_samples": len(X),
                    "metrics": eval_metrics,
                    "feature_columns": TABULAR_FEATURE_COLUMNS
                }
                with open(os.path.join(output_dir, "metadata.json"), "w") as f:
                    json.dump(metadata, f, indent=2)

                # Log Artifacts
                run.log_artifact(artifact_path)
                run.log_artifact(scaler_path)
                run.log_artifact(os.path.join(output_dir, "metadata.json"))

                # Register Model in MLflow Model Registry
                run.log_model(
                    model=model,
                    flavor="sklearn",
                    artifact_path="isolation_forest_model",
                    registered_model_name=f"IsolationForest_{tenant_str}"
                )
                print(f"Model registered in MLflow Model Registry as 'IsolationForest_{tenant_str}'")
                
                # Clear tool cache if possible
                try:
                    from app.api.dependencies import get_isolation_forest
                    tool = get_isolation_forest()
                    tool.clear_cache(tenant_id)
                except:
                    pass

        except Exception as e:
            print(f"Training failed: {str(e)}")
            raise e

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tenant-id", type=str, help="UUID of the tenant to train for")
    parser.add_argument("--foundation", action="store_true", help="Train the foundation model")
    args = parser.parse_args()
    
    if not args.tenant_id and not args.foundation:
        print("ERROR: Must provide either --tenant-id or --foundation")
        sys.exit(1)

    t_id = None
    if args.tenant_id:
        try:
            t_id = UUID(args.tenant_id)
        except ValueError:
            print(f"Invalid UUID: {args.tenant_id}")
            sys.exit(1)
            
    train_model(t_id, is_foundation=args.foundation)


