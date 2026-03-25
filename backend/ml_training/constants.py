"""
ml_training/constants.py

Single source of truth for all ML constants.
Import this in training scripts AND inference tools.
NEVER hardcode these values anywhere else.
"""

# Features used by Isolation Forest and Autoencoder
# ORDER MATTERS — must be identical in training and inference
TABULAR_FEATURE_COLUMNS = [
    "amount",
    "z_score",
    "deviation_ratio",
    "amount_vs_user_avg",
    "txn_count_last_24h",
    "freq_ratio",
    "day_of_week",
    "is_weekend",
]

# Features used by LSTM (time series — different from tabular)
LSTM_FEATURE_COLUMNS = [
    "amount",
    "day_of_week",
    "txn_count_last_24h",
]

# Sequence length for LSTM
LSTM_SEQUENCE_LENGTH = 30

# Minimum rows needed per model type
MIN_ROWS_ISOLATION_FOREST = 50    # increase to 500 in production
MIN_ROWS_AUTOENCODER = 100        # needs more data than IF
MIN_ROWS_LSTM = 150               # needs sequences of 30+ transactions

# Model file names (consistent everywhere)
ISOLATION_FOREST_FILENAME = "isolation_forest.joblib"
ISOLATION_FOREST_SCALER   = "isolation_forest_scaler.joblib"
AUTOENCODER_FILENAME      = "autoencoder.pt"
AUTOENCODER_SCALER        = "autoencoder_scaler.joblib"
AUTOENCODER_THRESHOLD     = "autoencoder_threshold.json"
LSTM_FILENAME             = "lstm_forecaster.pt"
LSTM_SCALER               = "lstm_scaler.joblib"
LSTM_METADATA             = "lstm_metadata.json"

# Base paths
ARTIFACTS_BASE_PATH  = "ml_training/artifacts"
FOUNDATION_PATH      = "ml_training/artifacts/foundation"

def get_tenant_artifact_path(tenant_id: str) -> str:
    return f"{ARTIFACTS_BASE_PATH}/{tenant_id}"

def get_model_file_path(tenant_id: str, filename: str) -> str:
    return f"{get_tenant_artifact_path(tenant_id)}/{filename}"

def get_foundation_file_path(filename: str) -> str:
    return f"{FOUNDATION_PATH}/{filename}"
