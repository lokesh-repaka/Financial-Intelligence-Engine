import torch
import torch.nn as nn
import torch.optim as optim
import pandas as pd
import numpy as np
import joblib
import os
import sys
from sklearn.preprocessing import StandardScaler
from sqlalchemy import select, create_engine
from sqlalchemy.orm import Session

# Add the backend directory to sys.path
sys.path.insert(0, os.path.realpath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import settings
from app.domain.models.feature import Feature
from app.domain.models.transaction import Transaction
from app.core.ml.constants import FEATURE_COLUMNS
from app.core.ml.autoencoder_model import AutoencoderModel

def train_autoencoder():
    print("Starting Autoencoder training...")
    
    try:
        sync_url = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
        engine = create_engine(sync_url)
        
        with Session(engine) as session:
            # Train only on "normal" transactions (hybrid_score < 40)
            from app.domain.models.anomaly import Anomaly
            from sqlalchemy import or_
            query = (
                select(Feature, Transaction.amount)
                .join(Transaction, Feature.transaction_id == Transaction.id)
                .outerjoin(Anomaly, Transaction.id == Anomaly.transaction_id)
                .where(or_(Anomaly.hybrid_score < 40, Anomaly.id == None)) # Normal or unanalyzed
            )
            results = session.execute(query).all()
            
            if len(results) < 100:
                print(f"Only {len(results)} samples found. Need at least 100 for deep learning. Skipping.")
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
            X = df[FEATURE_COLUMNS].fillna(0).values
            
            # 1. Scale
            scaler = StandardScaler()
            X_scaled = scaler.fit_transform(X)
            
            # 2. Convert to Tensors
            X_tensor = torch.FloatTensor(X_scaled)
            
            # 3. Model & Optimizer
            model = AutoencoderModel(input_dim=len(FEATURE_COLUMNS))
            criterion = nn.MSELoss()
            optimizer = optim.Adam(model.parameters(), lr=0.001)
            
            # 4. Train
            epochs = 50
            batch_size = 32
            model.train()
            for epoch in range(epochs):
                permutation = torch.randperm(X_tensor.size()[0])
                for i in range(0, X_tensor.size()[0], batch_size):
                    optimizer.zero_grad()
                    indices = permutation[i:i+batch_size]
                    batch_x = X_tensor[indices]
                    
                    outputs = model(batch_x)
                    loss = criterion(outputs, batch_x)
                    loss.backward()
                    optimizer.step()
                
                if (epoch + 1) % 10 == 0:
                    print(f"Epoch [{epoch+1}/{epochs}], Loss: {loss.item():.4f}")

            # 5. Compute Reconstruction Threshold (95th percentile)
            model.eval()
            with torch.no_grad():
                preds = model(X_tensor)
                mse = torch.mean((X_tensor - preds)**2, dim=1).numpy()
                threshold = np.percentile(mse, 95)
                print(f"Reconstruction threshold set to: {threshold:.4f}")

            # 6. Save Assets
            os.makedirs("ml_training/artifacts", exist_ok=True)
            torch.save(model.state_dict(), "ml_training/artifacts/autoencoder.pt")
            joblib.dump(scaler, "ml_training/artifacts/scaler.joblib")
            joblib.dump({"reconstruction_threshold": threshold}, "ml_training/artifacts/threshold.joblib")
            
            print("Autoencoder training complete.")

    except Exception as e:
        print(f"Training failed: {str(e)}")

if __name__ == "__main__":
    train_autoencoder()
