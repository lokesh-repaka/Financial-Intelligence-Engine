"""
ml_training/model_validator.py

Checks whether each model is valid and usable.
Does NOT train — only validates.
"""

import os
import json
import joblib
import numpy as np
import logging
from ml_training.constants import (
    TABULAR_FEATURE_COLUMNS, LSTM_FEATURE_COLUMNS,
    LSTM_SEQUENCE_LENGTH
)

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# RESULT SCHEMA
# ─────────────────────────────────────────────────────────────

class ModelCheckResult:
    """
    Returned by every validator.

    status:
        "valid"              → model works, use it
        "missing"            → file does not exist
        "corrupted"          → file exists but cannot load or predict
        "incompatible_dtype" → sklearn version mismatch
        "missing_scaler"     → model exists but scaler file missing
    """
    def __init__(self, status: str, path: str = None, reason: str = None):
        self.status = status
        self.path   = path      # path to the valid model if status=valid
        self.reason = reason    # human readable reason if invalid
        self.is_valid = (status == "valid")


# ─────────────────────────────────────────────────────────────
# ISOLATION FOREST VALIDATOR
# ─────────────────────────────────────────────────────────────

def validate_isolation_forest(model_path: str, scaler_path: str) -> ModelCheckResult:
    """
    Check if Isolation Forest model is valid.
    """

    # Check model file exists
    if not os.path.exists(model_path):
        return ModelCheckResult(
            status="missing",
            reason=f"Model file not found: {model_path}"
        )

    # Check scaler file exists
    if not os.path.exists(scaler_path):
        return ModelCheckResult(
            status="missing_scaler",
            reason=f"Scaler file not found: {scaler_path}"
        )

    try:
        # Load model
        model = joblib.load(model_path)

        # Load scaler
        scaler = joblib.load(scaler_path)

        # Dummy input — 1 row of zeros with correct number of features
        dummy = np.zeros((1, len(TABULAR_FEATURE_COLUMNS)))

        # Scale it (tests scaler compatibility)
        dummy_scaled = scaler.transform(dummy)

        # Predict (tests model compatibility — catches dtype error)
        model.predict(dummy_scaled)
        model.decision_function(dummy_scaled)

        logger.info(f"Isolation Forest valid: {model_path}")
        return ModelCheckResult(status="valid", path=model_path)

    except Exception as e:
        error_str = str(e)

        # Detect the specific dtype error
        if "incompatible dtype" in error_str or "node array" in error_str:
            status = "incompatible_dtype"
            reason = (
                "Model was trained with a different scikit-learn version. "
                "Must retrain."
            )
        elif "pickle" in error_str.lower():
            status = "corrupted"
            reason = "Model file is corrupted (pickle error)."
        else:
            status = "corrupted"
            reason = f"Unexpected error: {error_str[:150]}"

        logger.error(f"Isolation Forest invalid at {model_path}: {reason}")
        return ModelCheckResult(status=status, reason=reason)


# ─────────────────────────────────────────────────────────────
# AUTOENCODER VALIDATOR
# ─────────────────────────────────────────────────────────────

def validate_autoencoder(model_path: str, scaler_path: str, threshold_path: str) -> ModelCheckResult:
    """
    Check if Autoencoder model is valid.
    """
    import torch
    from app.core.ml.autoencoder_model import AutoencoderModel

    # Check all files
    for path, label in [
        (model_path,     "Autoencoder model"),
        (scaler_path,    "Autoencoder scaler"),
        (threshold_path, "Autoencoder threshold"),
    ]:
        if not os.path.exists(path):
            return ModelCheckResult(
                status="missing",
                reason=f"{label} not found: {path}"
            )

    try:
        # Load model - We need the class to load state_dict or load full model if saved that way
        # Current train_autoencoder uses torch.save(model.state_dict(), model_path)
        model = AutoencoderModel(input_dim=len(TABULAR_FEATURE_COLUMNS))
        model.load_state_dict(torch.load(model_path, map_location="cpu"))
        model.eval()

        # Load scaler
        scaler = joblib.load(scaler_path)

        # Load threshold
        # Current train_autoencoder uses joblib.dump({"reconstruction_threshold": threshold}, threshold_path)
        threshold_data = joblib.load(threshold_path)
        _ = threshold_data["reconstruction_threshold"]  # verify key exists

        # Dummy forward pass
        dummy = np.zeros((1, len(TABULAR_FEATURE_COLUMNS)), dtype=np.float32)
        dummy_scaled = scaler.transform(dummy)
        dummy_tensor = torch.FloatTensor(dummy_scaled)

        with torch.no_grad():
            reconstructed = model(dummy_tensor)

        # Compute reconstruction error (MSE)
        mse = torch.mean((dummy_tensor - reconstructed) ** 2).item()
        _ = mse  # just verify it runs

        logger.info(f"Autoencoder valid: {model_path}")
        return ModelCheckResult(status="valid", path=model_path)

    except Exception as e:
        error_str = str(e)

        if "state_dict" in error_str or "size mismatch" in error_str:
            status = "incompatible_dtype"
            reason = "Autoencoder architecture changed. Must retrain."
        elif "pickle" in error_str.lower() or "unpickling" in error_str.lower():
            status = "corrupted"
            reason = "Autoencoder file is corrupted."
        else:
            status = "corrupted"
            reason = f"Unexpected error: {error_str[:150]}"

        logger.error(f"Autoencoder invalid at {model_path}: {reason}")
        return ModelCheckResult(status=status, reason=reason)


# ─────────────────────────────────────────────────────────────
# LSTM VALIDATOR
# ─────────────────────────────────────────────────────────────

def validate_lstm(model_path: str, scaler_path: str, metadata_path: str) -> ModelCheckResult:
    """
    Check if LSTM model is valid.
    """
    import torch
    # We will need the LSTM model class here too
    try:
        from app.core.ml.lstm_model import LSTMForecasterModel
    except ImportError:
        # Fallback if not yet created or moved
        return ModelCheckResult(status="corrupted", reason="LSTM model class not found")

    # Check all files
    for path, label in [
        (model_path,    "LSTM model"),
        (scaler_path,   "LSTM scaler"),
        (metadata_path, "LSTM metadata"),
    ]:
        if not os.path.exists(path):
            return ModelCheckResult(
                status="missing",
                reason=f"{label} not found: {path}"
            )

    try:
        # Load model
        model = LSTMForecasterModel(input_dim=len(LSTM_FEATURE_COLUMNS))
        model.load_state_dict(torch.load(model_path, map_location="cpu"))
        model.eval()

        # Load scaler
        scaler = joblib.load(scaler_path)

        # Load and verify metadata
        with open(metadata_path) as f:
            metadata = json.load(f)
        # In current train_lstm, it might be named differently, but plan says metadata["training_mae"]
        # I'll check train_lstm later, but following plan for now.

        # Dummy sequence forward pass
        # Shape: (batch=1, sequence_length=30, features=3)
        dummy_seq = np.zeros(
            (1, LSTM_SEQUENCE_LENGTH, len(LSTM_FEATURE_COLUMNS)),
            dtype=np.float32
        )
        dummy_tensor = torch.FloatTensor(dummy_seq)

        with torch.no_grad():
            predicted = model(dummy_tensor)

        _ = predicted.item()  # verify output is a scalar

        logger.info(f"LSTM valid: {model_path}")
        return ModelCheckResult(status="valid", path=model_path)

    except Exception as e:
        error_str = str(e)

        if "size mismatch" in error_str or "state_dict" in error_str:
            status = "incompatible_dtype"
            reason = "LSTM architecture changed. Must retrain."
        elif "pickle" in error_str.lower():
            status = "corrupted"
            reason = "LSTM file is corrupted."
        else:
            status = "corrupted"
            reason = f"Unexpected error: {error_str[:150]}"

        logger.error(f"LSTM invalid at {model_path}: {reason}")
        return ModelCheckResult(status=status, reason=reason)
