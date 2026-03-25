import torch
import torch.nn as nn
import torch.optim as optim
import pandas as pd
import numpy as np
import joblib
import os
import sys
import time
import argparse
import json
from sklearn.preprocessing import StandardScaler
from sqlalchemy import select, create_engine, desc
from sqlalchemy.orm import Session
from datetime import datetime
from uuid import UUID
from typing import Optional

# Add the backend directory to sys.path
sys.path.insert(0, os.path.realpath(os.path.join(os.path.dirname(__file__), "..")))

from app.config import settings
from app.domain.models.feature import Feature
from app.domain.models.transaction import Transaction
from ml_training.constants import (
    LSTM_FEATURE_COLUMNS,
    LSTM_SEQUENCE_LENGTH,
    LSTM_FILENAME,
    LSTM_SCALER,
    LSTM_METADATA,
    get_model_file_path,
    get_foundation_file_path,
    get_tenant_artifact_path
)
from app.core.ml.lstm_model import LSTMForecasterModel
from app.services.data_validation_service import DataValidationService
from ml_training.mlflow_utils import MLflowRun, create_data_snapshot
from ml_training.evaluation import evaluate_anomaly_detector, inject_synthetic_anomalies

def train_model(incremental: bool = False, tenant_id: Optional[UUID] = None, is_foundation: bool = False):
    tenant_str = str(tenant_id) if tenant_id else "foundation"
    print(f"Starting LSTM {'incremental ' if incremental else ''}training for: {tenant_str}")
    
    if is_foundation:
        output_dir = get_foundation_file_path("")
        experiment = "foundation-model"
    else:
        output_dir = get_tenant_artifact_path(str(tenant_id))
        experiment = f"tenant-{tenant_id}"
    
    os.makedirs(output_dir, exist_ok=True)
    
    DATA_PATH = "ml_training/data/transactions_training.csv"
    
    with MLflowRun(model_name=f"lstm_forecaster_{tenant_str}") as run:
        params = {
            "tenant_id": tenant_str,
            "lr": 0.0005 if incremental else 0.001,
            "epochs": 15 if incremental else 40,
            "batch_size": 16,
            "hidden_dim": 64,
            "num_layers": 2,
            "seq_len": LSTM_SEQUENCE_LENGTH,
            "incremental": incremental,
            "python_version": sys.version.split()[0],
            "torch_version": torch.__version__,
            "training_date": datetime.utcnow().isoformat(),
            "data_hash": create_data_snapshot(DATA_PATH) if os.path.exists(DATA_PATH) else "no_data_file"
        }
        run.log_params(params)

        try:
            sync_url = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
            engine = create_engine(sync_url)
            
            start_time = time.time()
            with Session(engine) as session:
                query = (
                    select(Transaction.user_id, Transaction.amount, Transaction.date, Feature.day_of_week, Feature.txn_count_last_24h)
                    .join(Feature, Transaction.id == Feature.transaction_id)
                    .order_by(Transaction.user_id, Transaction.date)
                )
                
                if tenant_id and not is_foundation:
                    query = query.where(Transaction.tenant_id == tenant_id)

                if incremental:
                    from datetime import timedelta
                    cutoff = datetime.utcnow() - timedelta(days=60)
                    query = query.where(Transaction.created_at > cutoff)

                results = session.execute(query).all()
                
                if not results:
                    print("No data found. Skipping.")
                    return

                df_raw = pd.DataFrame([dict(r._asdict()) for r in results])
                
                # --- DATA VALIDATION ---
                validator = DataValidationService(project_root="backend")
                val_result = validator.validate_training_data(df_raw)
                
                if val_result.severity == "critical" and not incremental:
                    print(f"CRITICAL VALIDATION FAILURE: {val_result.failures}")
                    print("Aborting training due to data quality issues.")
                    return

                df = df_raw.copy()
                df["amount"] = df["amount"].astype(float)
                df["txn_count_last_24h"] = df["txn_count_last_24h"].fillna(0)
                
                # Per-user sliding window
                seq_len = params["seq_len"]
                X_sequences = []
                y_targets = []
                
                for user_id, group in df.groupby("user_id"):
                    if len(group) <= seq_len:
                        continue
                    
                    group_values = group[["amount", "day_of_week", "txn_count_last_24h"]].values
                    for i in range(len(group_values) - seq_len):
                        X_sequences.append(group_values[i : i+seq_len])
                        y_targets.append(group_values[i+seq_len, 0])
                
                if len(X_sequences) < 20 and incremental:
                    print("Not enough sequences for incremental training. Skipping.")
                    return
                elif len(X_sequences) < 50 and not incremental:
                    print(f"Only {len(X_sequences)} sequences generated. Need more data. Skipping.")
                    return

                X = np.array(X_sequences)
                y = np.array(y_targets).reshape(-1, 1)
                run.log_params({"training_sequences": len(X)})
                
                # 1. Scale
                scaler_path = os.path.join(output_dir, LSTM_SCALER)
                if incremental and os.path.exists(scaler_path):
                    scaler = joblib.load(scaler_path)
                    X_reshaped = X.reshape(-1, 3)
                    X_scaled = scaler.transform(X_reshaped).reshape(X.shape)
                    y_scaled = (y - scaler.mean_[0]) / scaler.scale_[0]
                else:
                    scaler = StandardScaler()
                    X_reshaped = X.reshape(-1, 3)
                    X_scaled = scaler.fit_transform(X_reshaped).reshape(X.shape)
                    y_scaled = (y - scaler.mean_[0]) / scaler.scale_[0]
                
                # 2. Convert to Tensors
                X_tensor = torch.FloatTensor(X_scaled)
                y_tensor = torch.FloatTensor(y_scaled)
                
                # 3. Model
                model = LSTMForecasterModel(input_dim=3)
                
                model_path = os.path.join(output_dir, LSTM_FILENAME)
                if incremental and os.path.exists(model_path):
                    try:
                        model.load_state_dict(torch.load(model_path))
                        print("Loaded existing LSTM weights.")
                    except:
                        pass

                criterion = nn.L1Loss()
                optimizer = optim.Adam(model.parameters(), lr=params["lr"])
                
                # 4. Train
                model.train()
                batch_size = params["batch_size"]
                for epoch in range(params["epochs"]):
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
                    
                    if (epoch + 1) % 5 == 0 or epoch == 0:
                        avg_loss = epoch_loss / (len(X_tensor) / batch_size)
                        print(f"Epoch [{epoch+1}/{params['epochs']}], Loss: {avg_loss:.6f}")
                        run.log_metrics({"loss": avg_loss}, step=epoch+1)

                # 5. Compute MAE Threshold
                model.eval()
                with torch.no_grad():
                    preds_scaled = model(X_tensor).numpy()
                    preds = preds_scaled * scaler.scale_[0] + scaler.mean_[0]
                    mae = np.mean(np.abs(y - preds))
                    print(f"Mean Absolute Error: ${mae:.2f}")
                    run.log_metrics({"training_mae": mae})

                # 6. Evaluation with Synthetic Anomalies
                n_eval = int(len(y) * 0.05)
                if n_eval > 0:
                    eval_indices = np.random.choice(len(y), n_eval, replace=False)
                    y_eval = y.copy()
                    y_true = np.zeros(len(y))
                    for idx in eval_indices:
                        val = y_eval[idx]
                        if hasattr(val, '__mul__') and not isinstance(val, (int, float, np.number)):
                            val = float(val)
                        y_eval[idx] = val * np.random.uniform(5, 10)
                        y_true[idx] = 1
                    
                    model.eval()
                    with torch.no_grad():
                        eval_preds_scaled = model(X_tensor).numpy()
                        eval_preds = eval_preds_scaled * scaler.scale_[0] + scaler.mean_[0]
                        eval_errors = np.abs(y_eval - eval_preds).flatten()
                        y_pred_eval = np.where(eval_errors > (mae * 2), 1, 0)
                    
                    eval_metrics = evaluate_anomaly_detector(y_true, y_pred_eval)
                    print(f"Synthetic Evaluation: F1={eval_metrics['f1_score']:.2f}, Recall={eval_metrics['recall']:.2f}")
                else:
                    eval_metrics = {}

                training_time = time.time() - start_time
                run.log_metrics({"training_time_seconds": training_time, **eval_metrics})

                # 7. Save Assets
                torch.save(model.state_dict(), model_path)
                joblib.dump(scaler, scaler_path)
                
                metadata = {
                    "tenant_id": tenant_str,
                    "last_trained": datetime.utcnow().isoformat(),
                    "training_samples": len(X),
                    "training_mae": float(mae),
                    "feature_columns": LSTM_FEATURE_COLUMNS
                }
                with open(os.path.join(output_dir, LSTM_METADATA), "w") as f:
                    json.dump(metadata, f, indent=2)

                # Log Artifacts
                run.log_artifact(model_path)
                run.log_artifact(scaler_path)
                run.log_artifact(os.path.join(output_dir, LSTM_METADATA))
                
                run.log_model(
                    model=model,
                    flavor="pytorch",
                    artifact_path="lstm_model",
                    registered_model_name=f"LSTMForecaster_{tenant_str}"
                )
                
                # Clear tool cache (Skipped in CLI)
                print(f"LSTM training complete for {tenant_str}.")

        except Exception as e:
            print(f"Training failed: {str(e)}")
            raise e

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--incremental", action="store_true", help="Enable incremental training")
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
            
    train_model(incremental=args.incremental, tenant_id=t_id, is_foundation=args.foundation)
