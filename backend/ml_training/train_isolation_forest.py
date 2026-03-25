import asyncio
import pandas as pd
import numpy as np
import joblib
import os
import sys
import mlflow
from sklearn.ensemble import IsolationForest
from sqlalchemy import select, create_engine
from sqlalchemy.orm import Session

# Add the backend directory to sys.path to allow imports
sys.path.insert(0, os.path.realpath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import settings
from app.domain.models.feature import Feature
from app.domain.models.transaction import Transaction
from app.core.ml.constants import FEATURE_COLUMNS

def train_model():
    print("Starting Isolation Forest training with MLflow logging...")
    
    # MLflow Setup
    mlflow.set_tracking_uri("sqlite:///mlflow.db")
    mlflow.set_experiment("IsolationForest_Anomaly_Detection")

    try:
        # Convert asyncpg URL to psycopg2
        sync_url = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
        engine = create_engine(sync_url)
        
        with Session(engine) as session:
            query = select(Feature, Transaction.amount).join(Transaction, Feature.transaction_id == Transaction.id)
            results = session.execute(query).all()
            
            if not results:
                print("No features found in database. Skipping training.")
                return

            data = []
            for feat, amt in results:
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
                data.append(row)
            
            df = pd.DataFrame(data)
            X = df[FEATURE_COLUMNS]
            
            # Handle NaN
            X["txn_count_last_24h"] = X["txn_count_last_24h"].fillna(0)
            for col in ["z_score", "deviation_ratio", "amount_vs_user_avg", "freq_ratio"]:
                X[col] = X[col].fillna(X[col].median() if not X[col].isna().all() else 0)

            with mlflow.start_run():
                n_estimators = 200
                contamination = 0.05
                random_state = 42
                
                print(f"Training on {len(X)} samples...")
                model = IsolationForest(
                    n_estimators=n_estimators,
                    contamination=contamination,
                    random_state=random_state,
                    n_jobs=-1
                )
                model.fit(X)
                
                # Metrics
                preds = model.predict(X)
                anomaly_count = int((preds == -1).sum())
                anomaly_rate = anomaly_count / len(X)
                
                # MLflow Log
                mlflow.log_param("n_estimators", n_estimators)
                mlflow.log_param("contamination", contamination)
                mlflow.log_param("sample_size", len(X))
                mlflow.log_metric("anomaly_count", anomaly_count)
                mlflow.log_metric("anomaly_rate", anomaly_rate)
                
                # Save artifact locally and to MLflow
                artifact_path = "ml_training/artifacts/isolation_forest.joblib"
                os.makedirs(os.path.dirname(artifact_path), exist_ok=True)
                joblib.dump(model, artifact_path)
                mlflow.log_artifact(artifact_path)
                
                print(f"Detected {anomaly_count} anomalies ({anomaly_rate*100:.2f}%)")
                print(f"Model saved and logged to MLflow.")

    except Exception as e:
        print(f"Training failed: {str(e)}")

if __name__ == "__main__":
    train_model()
