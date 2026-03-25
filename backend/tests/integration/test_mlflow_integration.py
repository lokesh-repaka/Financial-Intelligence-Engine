import pytest
from unittest.mock import MagicMock, patch
import pandas as pd
from ml_training.train_isolation_forest import train_model

@patch("ml_training.train_isolation_forest.Session")
@patch("ml_training.train_isolation_forest.create_engine")
@patch("ml_training.train_isolation_forest.MLflowRun")
@patch("ml_training.train_isolation_forest.joblib.dump")
def test_train_isolation_forest_mlflow_integration(mock_dump, mock_mlflow_run, mock_engine, mock_session):
    # Setup mock data
    mock_feat = MagicMock()
    mock_feat.z_score = 0.5
    mock_feat.deviation_ratio = 1.2
    mock_feat.amount_vs_user_avg = 100
    mock_feat.txn_count_last_24h = 5
    mock_feat.freq_ratio = 1.1
    mock_feat.day_of_week = 1
    mock_feat.is_weekend = False
    mock_feat.transaction_id = "test_id"
    
    mock_amt = 150.0
    
    # Mock database session results
    mock_session_instance = mock_session.return_value.__enter__.return_value
    mock_session_instance.execute.return_value.all.return_value = [
        (mock_feat, mock_amt) for _ in range(10)
    ]
    
    # Mock MLflowRun context manager
    mock_run_instance = mock_mlflow_run.return_value.__enter__.return_value
    
    # Run training
    train_model()
    
    # Verify MLflow calls
    assert mock_mlflow_run.called
    assert mock_run_instance.log_params.called
    assert mock_run_instance.log_metrics.called
    assert mock_run_instance.log_artifact.called
    
    # Verify parameters logged
    called_params = mock_run_instance.log_params.call_args_list[0][0][0]
    assert "n_estimators" in called_params
    assert "contamination" in called_params
    
    # Verify metrics logged
    called_metrics = mock_run_instance.log_metrics.call_args_list[0][0][0]
    assert "training_time_seconds" in called_metrics
    assert "detected_anomaly_count" in called_metrics
