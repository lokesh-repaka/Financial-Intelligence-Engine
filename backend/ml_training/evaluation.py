import numpy as np
import pandas as pd
from sklearn.metrics import precision_score, recall_score, f1_score, confusion_matrix

def evaluate_anomaly_detector(y_true, y_pred_labels):
    """
    Compute standard classification metrics for anomaly detection.
    y_true: 0 for normal, 1 for anomaly
    y_pred_labels: -1 for anomaly, 1 for normal (Scikit-Learn style) or 0/1 (where 1 is anomaly)
    """
    y_pred_labels = np.array(y_pred_labels)
    
    # Heuristic: if any label is -1, it's definitely sklearn style.
    # If all labels are 1, it might be sklearn style (all normal).
    # If we have 0s and 1s, it's likely standard binary.
    
    # Better approach: check if labels are exclusively in {1, -1}
    is_sklearn_style = np.all(np.isin(y_pred_labels, [1, -1]))
    
    if is_sklearn_style:
        y_pred = np.where(y_pred_labels == -1, 1, 0)
    else:
        y_pred = y_pred_labels

    precision = precision_score(y_true, y_pred, zero_division=0)
    recall = recall_score(y_true, y_pred, zero_division=0)
    f1 = f1_score(y_true, y_pred, zero_division=0)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()

    return {
        "precision": float(precision),
        "recall": float(recall),
        "f1_score": float(f1),
        "true_positives": int(tp),
        "false_positives": int(fp),
        "true_negatives": int(tn),
        "false_negatives": int(fn)
    }

def inject_synthetic_anomalies(df, columns, contamination=0.05):
    """
    Inject synthetic anomalies for evaluation purposes.
    Returns a copy of the dataframe and the true labels.
    """
    eval_df = df.copy()
    n_anomalies = int(len(df) * contamination)
    indices = np.random.choice(df.index, n_anomalies, replace=False)
    
    y_true = np.zeros(len(df))
    y_true[indices] = 1
    
    # Simple injection: multiply selected columns by 5x-10x
    for idx in indices:
        for col in columns:
            val = eval_df.at[idx, col]
            # Convert Decimal to float if needed
            if hasattr(val, '__mul__') and not isinstance(val, (int, float, np.number)):
                val = float(val)
            eval_df.at[idx, col] = val * np.random.uniform(5, 10)
            
    return eval_df, y_true
