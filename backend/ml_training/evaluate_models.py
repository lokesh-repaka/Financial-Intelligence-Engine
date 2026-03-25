import pandas as pd
import numpy as np
import joblib
import os
import sys
import mlflow
from sklearn.metrics import silhouette_score, mean_absolute_error
from sqlalchemy import select, create_engine
from sqlalchemy.orm import Session

# Add the backend directory to sys.path
sys.path.insert(0, os.path.realpath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import settings
from app.domain.models.feature import Feature
from app.domain.models.transaction import Transaction
from app.core.ml.constants import FEATURE_COLUMNS

def evaluate_models():
    """
    Evaluates the current state of trained models.
    """
    print("🚀 Starting Model Evaluation Suite...")
    
    # MLflow Setup
    mlflow.set_tracking_uri("sqlite:///mlflow.db")
    mlflow.set_experiment("Model_Evaluation_Metrics")

    try:
        sync_url = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
        engine = create_engine(sync_url)
        
        with mlflow.start_run(run_name="Evaluation_Run"):
            with Session(engine) as session:
                # 1. Evaluate K-Means (Silhouette Score)
                model_path = "ml_training/artifacts/kmeans/kmeans_model.joblib"
                scaler_path = "ml_training/artifacts/kmeans/kmeans_scaler.joblib"
                
                if os.path.exists(model_path) and os.path.exists(scaler_path):
                    kmeans = joblib.load(model_path)
                    scaler = joblib.load(scaler_path)
                    
                    # Fetch fresh vendor data
                    from sqlalchemy import text
                    query = text("""
                        SELECT AVG(amount), COUNT(*), STDDEV(amount)
                        FROM transactions GROUP BY vendor_id HAVING COUNT(*) >= 2
                    """)
                    data = session.execute(query).all()
                    if data:
                        df = pd.DataFrame(data).fillna(0)
                        X_scaled = scaler.transform(df)
                        score = silhouette_score(X_scaled, kmeans.labels_)
                        print(f"K-Means Silhouette Score: {score:.4f}")
                        mlflow.log_metric("kmeans_silhouette_score", float(score))

                # 2. Evaluate Isolation Forest (Anomaly Rate Check)
                if os.path.exists("ml_training/artifacts/isolation_forest.joblib"):
                    iso = joblib.load("ml_training/artifacts/isolation_forest.joblib")
                    query = select(Feature, Transaction.amount).join(Transaction, Feature.transaction_id == Transaction.id)
                    results = session.execute(query).all()
                    if results:
                        rows = []
                        for feat, amt in results:
                            rows.append({
                                "amount": float(amt), "z_score": feat.z_score, "deviation_ratio": feat.deviation_ratio,
                                "amount_vs_user_avg": feat.amount_vs_user_avg, "txn_count_last_24h": feat.txn_count_last_24h,
                                "freq_ratio": feat.freq_ratio, "day_of_week": feat.day_of_week, "is_weekend": 1 if feat.is_weekend else 0
                            })
                        df = pd.DataFrame(rows)
                        X = df[FEATURE_COLUMNS].fillna(0)
                        preds = iso.predict(X)
                        rate = (preds == -1).sum() / len(X)
                        print(f"Isolation Forest Anomaly Rate: {rate:.4f}")
                        mlflow.log_metric("iso_forest_anomaly_rate", float(rate))

            print("✅ Model Evaluation Complete.")

    except Exception as e:
        print(f"Evaluation failed: {str(e)}")

if __name__ == "__main__":
    evaluate_models()
