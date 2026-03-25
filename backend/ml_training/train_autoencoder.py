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
from sqlalchemy import select, create_engine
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
    TABULAR_FEATURE_COLUMNS,
    AUTOENCODER_FILENAME,
    AUTOENCODER_SCALER,
    AUTOENCODER_THRESHOLD,
    get_model_file_path,
    get_foundation_file_path,
    get_tenant_artifact_path
)
from app.core.ml.autoencoder_model import AutoencoderModel
from app.services.data_validation_service import DataValidationService
from ml_training.mlflow_utils import MLflowRun, create_data_snapshot
from ml_training.evaluation import evaluate_anomaly_detector, inject_synthetic_anomalies

def train_model(incremental: bool = False, tenant_id: Optional[UUID] = None, is_foundation: bool = False):
    tenant_str = str(tenant_id) if tenant_id else "foundation"
    print(f"Starting Autoencoder {'incremental ' if incremental else ''}training for: {tenant_str}")
    
    if is_foundation:
        output_dir = get_foundation_file_path("")
        experiment = "foundation-model"
    else:
        output_dir = get_tenant_artifact_path(str(tenant_id))
        experiment = f"tenant-{tenant_id}"
    
    os.makedirs(output_dir, exist_ok=True)
    
    DATA_PATH = "ml_training/data/transactions_training.csv"
    
    with MLflowRun(model_name=f"autoencoder_{tenant_str}") as run:
        params = {
            "tenant_id": tenant_str,
            "lr": 0.0005 if incremental else 0.001,
            "epochs": 10 if incremental else 50,
            "batch_size": 32,
            "input_dim": len(TABULAR_FEATURE_COLUMNS),
            "percentile_threshold": 95,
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
                from app.domain.models.anomaly import Anomaly
                from sqlalchemy import or_
                query = (
                    select(Feature, Transaction.amount)
                    .join(Transaction, Feature.transaction_id == Transaction.id)
                    .outerjoin(Anomaly, Transaction.id == Anomaly.transaction_id)
                    .where(or_(Anomaly.hybrid_score < 40, Anomaly.id == None))
                )
                
                if tenant_id and not is_foundation:
                    query = query.where(Transaction.tenant_id == tenant_id)

                if incremental:
                    from datetime import timedelta
                    cutoff = datetime.utcnow() - timedelta(days=30)
                    query = query.where(Transaction.created_at > cutoff)

                results = session.execute(query).all()
                
                if len(results) < 20 and incremental:
                    print(f"Not enough new data for incremental training for {tenant_str}. Skipping.")
                    return
                elif len(results) < 100 and not incremental:
                    print(f"Only {len(results)} samples found for {tenant_str}. Need at least 100. Skipping.")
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
                
                # --- DATA VALIDATION ---
                validator = DataValidationService(project_root="backend")
                val_result = validator.validate_training_data(df)
                
                if val_result.severity == "critical" and not incremental:
                    print(f"CRITICAL VALIDATION FAILURE: {val_result.failures}")
                    print("Aborting training due to data quality issues.")
                    return
                
                X_raw = df[TABULAR_FEATURE_COLUMNS].copy()
                run.log_params({"training_samples": len(X_raw)})
                
                # 1. Scale
                scaler_path = os.path.join(output_dir, AUTOENCODER_SCALER)
                if incremental and os.path.exists(scaler_path):
                    scaler = joblib.load(scaler_path)
                    X_scaled = scaler.transform(X_raw.fillna(0).values)
                else:
                    scaler = StandardScaler()
                    X_scaled = scaler.fit_transform(X_raw.fillna(0).values)
                
                # 2. Convert to Tensors
                X_tensor = torch.FloatTensor(X_scaled)
                
                # 3. Model & Optimizer
                model = AutoencoderModel(input_dim=params["input_dim"])
                
                # Load existing weights if incremental
                model_path = os.path.join(output_dir, AUTOENCODER_FILENAME)
                if incremental and os.path.exists(model_path):
                    try:
                        model.load_state_dict(torch.load(model_path))
                        print("Loaded existing model weights for incremental training.")
                    except Exception as e:
                        print(f"Failed to load weights: {e}. Starting from scratch.")

                criterion = nn.MSELoss()
                optimizer = optim.Adam(model.parameters(), lr=params["lr"])
                
                # 4. Train
                epochs = params["epochs"]
                batch_size = params["batch_size"]
                model.train()
                for epoch in range(epochs):
                    permutation = torch.randperm(X_tensor.size()[0])
                    epoch_loss = 0
                    for i in range(0, X_tensor.size()[0], batch_size):
                        optimizer.zero_grad()
                        indices = permutation[i:i+batch_size]
                        batch_x = X_tensor[indices]
                        
                        outputs = model(batch_x)
                        loss = criterion(outputs, batch_x)
                        loss.backward()
                        optimizer.step()
                        epoch_loss += loss.item()
                    
                    if (epoch + 1) % 5 == 0 or epoch == 0:
                        avg_loss = epoch_loss / (len(X_tensor) / batch_size)
                        print(f"Epoch [{epoch+1}/{epochs}], Loss: {avg_loss:.4f}")
                        run.log_metrics({"loss": avg_loss}, step=epoch+1)

                # 5. Compute Reconstruction Threshold (95th percentile)
                model.eval()
                with torch.no_grad():
                    preds = model(X_tensor)
                    mse = torch.mean((X_tensor - preds)**2, dim=1).numpy()
                    threshold = np.percentile(mse, params["percentile_threshold"])
                    print(f"Reconstruction threshold set to: {threshold:.4f}")
                    run.log_metrics({"reconstruction_threshold": threshold})

                # 6. Evaluation with Synthetic Anomalies
                eval_df_raw, y_true = inject_synthetic_anomalies(X_raw, columns=["amount", "z_score"], contamination=0.05)
                eval_X_scaled = scaler.transform(eval_df_raw.fillna(0).values)
                eval_X_tensor = torch.FloatTensor(eval_X_scaled)
                
                model.eval()
                with torch.no_grad():
                    eval_preds_tensor = model(eval_X_tensor)
                    eval_mse = torch.mean((eval_X_tensor - eval_preds_tensor)**2, dim=1).numpy()
                    y_pred_eval = np.where(eval_mse > threshold, 1, 0)
                    
                eval_metrics = evaluate_anomaly_detector(y_true, y_pred_eval)
                print(f"Synthetic Evaluation: F1={eval_metrics['f1_score']:.2f}, Recall={eval_metrics['recall']:.2f}")

                training_time = time.time() - start_time
                run.log_metrics({
                    "training_time_seconds": training_time,
                    **eval_metrics
                })

                # 7. Save Assets
                model_path = os.path.join(output_dir, AUTOENCODER_FILENAME)
                scaler_path = os.path.join(output_dir, AUTOENCODER_SCALER)
                threshold_path = os.path.join(output_dir, AUTOENCODER_THRESHOLD)
                
                torch.save(model.state_dict(), model_path)
                joblib.dump(scaler, scaler_path)
                joblib.dump({"reconstruction_threshold": float(threshold)}, threshold_path)
                
                # Save Metadata
                metadata = {
                    "tenant_id": tenant_str,
                    "last_trained": datetime.utcnow().isoformat(),
                    "training_samples": len(X_raw),
                    "metrics": eval_metrics,
                    "reconstruction_threshold": float(threshold),
                    "feature_columns": TABULAR_FEATURE_COLUMNS
                }
                with open(os.path.join(output_dir, "metadata_ae.json"), "w") as f:
                    json.dump(metadata, f, indent=2)

                # Log Artifacts
                run.log_artifact(model_path)
                run.log_artifact(scaler_path)
                run.log_artifact(threshold_path)
                run.log_artifact(os.path.join(output_dir, "metadata_ae.json"))
                
                # Register Model in Model Registry
                run.log_model(
                    model=model,
                    flavor="pytorch",
                    artifact_path="autoencoder_model",
                    registered_model_name=f"Autoencoder_{tenant_str}"
                )
                print(f"Model registered in MLflow as 'Autoencoder_{tenant_str}'")
                
                # Clear tool cache
                try:
                    from app.api.dependencies import get_autoencoder
                    tool = get_autoencoder()
                    tool.clear_cache(tenant_id)
                except:
                    pass
                
                print(f"Autoencoder training complete for {tenant_str}.")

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



