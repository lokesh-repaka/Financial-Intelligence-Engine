import numpy as np
import pandas as pd
from ml_training.evaluation import evaluate_anomaly_detector, inject_synthetic_anomalies

def test_evaluate_anomaly_detector():
    # Perfect predictions
    y_true = np.array([0, 0, 1, 1])
    y_pred = np.array([1, 1, -1, -1])  # sklearn style (-1 is anomaly)
    
    metrics = evaluate_anomaly_detector(y_true, y_pred)
    assert metrics["f1_score"] == 1.0
    assert metrics["precision"] == 1.0
    assert metrics["recall"] == 1.0
    assert metrics["true_positives"] == 2
    
    # None detected
    y_true = np.array([0, 1])
    y_pred = np.array([1, 1])  # Both predicted as normal
    metrics = evaluate_anomaly_detector(y_true, y_pred)
    assert metrics["recall"] == 0.0
    assert metrics["true_positives"] == 0
