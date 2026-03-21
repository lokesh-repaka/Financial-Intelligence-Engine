import asyncio
import pandas as pd
import numpy as np
import joblib
import os
import sys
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
    print("Starting Isolation Forest training...")
    
    # Connect to DB (using sync engine for script simplicity)
    # Note: requires psycopg2-binary or similar. If not available, this script will fail.
    # The user can run this after installing necessary driver.
    try:
        # Convert asyncpg URL to psycopg2
        sync_url = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
        engine = create_engine(sync_url)
        
        with Session(engine) as session:
            # Join Feature and Transaction to get 'amount' which is in Transaction model
            # but usually we compute 'amount' into Features too as per F2 implementation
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
            
            # Select columns in specific order
            X = df[FEATURE_COLUMNS]
            
            # Handle NaN
            # fillna(0) for frequency
            X["txn_count_last_24h"] = X["txn_count_last_24h"].fillna(0)
            # fillna median for others
            for col in ["z_score", "deviation_ratio", "amount_vs_user_avg", "freq_ratio"]:
                X[col] = X[col].fillna(X[col].median() if not X[col].isna().all() else 0)

            print(f"Training on {len(X)} samples...")
            
            model = IsolationForest(
                n_estimators=200,
                contamination=0.05,
                random_state=42,
                n_jobs=-1
            )
            model.fit(X)
            
            # Verify contamination
            preds = model.predict(X)
            anomaly_count = (preds == -1).sum()
            print(f"Detected {anomaly_count} anomalies ({anomaly_count/len(X)*100:.2f}%)")
            
            # Save artifact
            artifact_path = "ml_training/artifacts/isolation_forest.joblib"
            os.makedirs(os.path.dirname(artifact_path), exist_ok=True)
            joblib.dump(model, artifact_path)
            print(f"Model saved to {artifact_path}")

    except Exception as e:
        print(f"Training failed: {str(e)}")

if __name__ == "__main__":
    train_model()
