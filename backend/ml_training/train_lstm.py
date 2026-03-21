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
from app.core.ml.lstm_model import LSTMForecasterModel

def train_lstm():
    print("Starting LSTM training...")
    
    try:
        sync_url = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
        engine = create_engine(sync_url)
        
        with Session(engine) as session:
            # We need users with history. 
            query = (
                select(Transaction.user_id, Transaction.amount, Transaction.date, Feature.day_of_week, Feature.txn_count_last_24h)
                .join(Feature, Transaction.id == Feature.transaction_id)
                .order_by(Transaction.user_id, Transaction.date)
            )
            results = session.execute(query).all()
            
            if not results:
                print("No data found. Skipping.")
                return

            df = pd.DataFrame([dict(r._asdict()) for r in results])
            df["amount"] = df["amount"].astype(float)
            df["txn_count_last_24h"] = df["txn_count_last_24h"].fillna(0)
            
            # Per-user sliding window
            seq_len = 30
            X_sequences = []
            y_targets = []
            
            for user_id, group in df.groupby("user_id"):
                if len(group) <= seq_len:
                    continue
                
                group_values = group[["amount", "day_of_week", "txn_count_last_24h"]].values
                for i in range(len(group_values) - seq_len):
                    X_sequences.append(group_values[i : i+seq_len])
                    y_targets.append(group_values[i+seq_len, 0]) # Target is next amount
            
            if len(X_sequences) < 100:
                print(f"Only {len(X_sequences)} sequences generated. Need more data. Skipping.")
                return

            X = np.array(X_sequences)
            y = np.array(y_targets).reshape(-1, 1)
            
            # 1. Scale
            # Note: We scale all 3 features. We need to save this scaler.
            scaler = StandardScaler()
            # Flatten X to scale, then reshape back
            X_reshaped = X.reshape(-1, 3)
            X_scaled = scaler.fit_transform(X_reshaped).reshape(X.shape)
            
            # Target scaling (using same scaler's amount params or separate)
            # For simplicity, we use the same scaler's logic but applied to y
            # Actually, standardizing targets is better for neural networks.
            y_scaled = (y - scaler.mean_[0]) / scaler.scale_[0]
            
            # 2. Convert to Tensors
            X_tensor = torch.FloatTensor(X_scaled)
            y_tensor = torch.FloatTensor(y_scaled)
            
            # 3. Model
            model = LSTMForecasterModel(input_dim=3)
            criterion = nn.L1Loss() # MAE
            optimizer = optim.Adam(model.parameters(), lr=0.001)
            
            # 4. Train
            epochs = 30
            batch_size = 32
            model.train()
            for epoch in range(epochs):
                permutation = torch.randperm(X_tensor.size()[0])
                epoch_loss = 0
                for i in range(0, X_tensor.size()[0], batch_size):
                    optimizer.zero_grad()
                    indices = permutation[i:i+batch_size]
                    batch_x, batch_y = X_tensor[indices], y_tensor[indices]
                    
                    outputs = model(batch_x)
                    loss = criterion(outputs, batch_y)
                    loss.backward()
                    optimizer.step()
                    epoch_loss += loss.item()
                
                if (epoch + 1) % 10 == 0:
                    print(f"Epoch [{epoch+1}/{epochs}], Loss: {epoch_loss/(X_tensor.size()[0]/batch_size):.4f}")

            # 5. Compute MAE Threshold (in real dollars)
            model.eval()
            with torch.no_grad():
                preds_scaled = model(X_tensor).numpy()
                preds = preds_scaled * scaler.scale_[0] + scaler.mean_[0]
                mae = np.mean(np.abs(y - preds))
                print(f"Training MAE: ${mae:.2f}. Threshold set to ${mae*2:.2f}")

            # 6. Save
            os.makedirs("ml_training/artifacts", exist_ok=True)
            torch.save(model.state_dict(), "ml_training/artifacts/lstm.pt")
            joblib.dump(scaler, "ml_training/artifacts/lstm_scaler.joblib")
            joblib.dump({"mae_threshold": float(mae)}, "ml_training/artifacts/lstm_threshold.joblib")
            
            print("LSTM training complete.")

    except Exception as e:
        print(f"Training failed: {str(e)}")

if __name__ == "__main__":
    train_lstm()
