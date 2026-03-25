# FIX-03 — Auto Model Check + Train All Models When Pipeline Triggered

> **Problem:** When user clicks "Run Analysis":
>   - Isolation Forest .joblib may be corrupted (dtype mismatch)
>   - Autoencoder .pt file may not exist
>   - LSTM .pt file may not exist
>   - Any missing/broken model crashes the entire pipeline
>
> **Solution:** Before running any scoring, check ALL 3 models.
> If any is missing or broken → train it first → then run pipeline.
>
> **Models Covered:**
>   1. Isolation Forest (scikit-learn .joblib)
>   2. Autoencoder (PyTorch .pt)
>   3. LSTM Forecaster (PyTorch .pt)
>
> **Priority:** P0 — Pipeline is broken without this
> **Depends on:** F5, F5b, F5c (all 3 ML engines), F15 (Celery)
> **Touches:** pipeline route, all 3 ML tools, model validator, training scripts

---

## 1. 🎯 Feature Goal

```
User clicks "Run Analysis"
      ↓
ModelReadinessService runs for this tenant
      ↓
Checks ALL 3 models:

  Isolation Forest      Autoencoder           LSTM
  ─────────────────     ────────────────      ──────────────
  exists? ──────────    exists? ──────────    exists? ──────
  compatible? ──────    loadable? ────────    loadable? ────
  can predict? ──────   can reconstruct? ──   can forecast? ─
       ↓                      ↓                     ↓
  VALID / INVALID        VALID / INVALID        VALID / INVALID
      ↓
For each INVALID model:
  - Delete broken file if exists
  - Check if tenant has enough data to train
  - If YES → train tenant-specific model
  - If NO  → use foundation model
      ↓
ALL 3 models now guaranteed valid
      ↓
Pipeline runs → scores every transaction
No crashes. No silent failures.
```

---

## 2. 🧩 Backend Plan

### Step 1 — Shared Constants File (`ml_training/constants.py`)

Create this file FIRST. Everything imports from here.
This prevents the feature column mismatch bug.

```python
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
```

---

### Step 2 — Model Validator (`ml_training/model_validator.py`)

One validator per model type. Each validator:
- Checks if file exists
- Tries to load it
- Runs a dummy prediction to verify compatibility
- Returns a clear status

```python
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
        "incompatible_dtype" → sklearn version mismatch (your current error)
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

    Steps:
    1. Check both files exist
    2. Load the model
    3. Load the scaler
    4. Run dummy predict + decision_function
       (this catches the dtype incompatibility error)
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

        # Detect the specific dtype error you are seeing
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

    Steps:
    1. Check all 3 files exist (model, scaler, threshold)
    2. Load the PyTorch model
    3. Load the scaler
    4. Load the reconstruction threshold
    5. Run a dummy forward pass
    """
    import torch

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
        # Load model
        model = torch.load(model_path, map_location="cpu")
        model.eval()

        # Load scaler
        scaler = joblib.load(scaler_path)

        # Load threshold
        with open(threshold_path) as f:
            threshold_data = json.load(f)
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

    Steps:
    1. Check all 3 files exist (model, scaler, metadata)
    2. Load the PyTorch model
    3. Load the scaler
    4. Load and verify metadata
    5. Run a dummy sequence forward pass
    """
    import torch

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
        model = torch.load(model_path, map_location="cpu")
        model.eval()

        # Load scaler
        scaler = joblib.load(scaler_path)

        # Load and verify metadata
        with open(metadata_path) as f:
            metadata = json.load(f)
        training_mae = metadata["training_mae"]  # verify key exists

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
```

---

### Step 3 — Model Readiness Service (`services/model_readiness_service.py`)

This is the main orchestrator. Called before every pipeline run.
Checks all 3 models, trains what is missing, returns final paths to use.

```python
"""
services/model_readiness_service.py

Called before every pipeline run.
Ensures all 3 models are valid for the given tenant.
Trains missing/broken models automatically.
"""

import os
import logging
import subprocess
from uuid import UUID

from ml_training.constants import (
    ISOLATION_FOREST_FILENAME, ISOLATION_FOREST_SCALER,
    AUTOENCODER_FILENAME, AUTOENCODER_SCALER, AUTOENCODER_THRESHOLD,
    LSTM_FILENAME, LSTM_SCALER, LSTM_METADATA,
    MIN_ROWS_ISOLATION_FOREST, MIN_ROWS_AUTOENCODER, MIN_ROWS_LSTM,
    get_model_file_path, get_foundation_file_path,
)
from ml_training.model_validator import (
    validate_isolation_forest,
    validate_autoencoder,
    validate_lstm,
    ModelCheckResult,
)

logger = logging.getLogger(__name__)


class ModelReadinessService:
    """
    Before pipeline runs, call ensure_all_models_ready().
    It returns ModelPaths with the correct path for each model to use.
    """

    def __init__(self, feature_repo, transaction_repo):
        self.feature_repo     = feature_repo
        self.transaction_repo = transaction_repo


    # ─────────────────────────────────────────────
    # MAIN ENTRY POINT
    # ─────────────────────────────────────────────

    async def ensure_all_models_ready(self, tenant_id: UUID) -> "ModelPaths":
        """
        Call this BEFORE running the pipeline.

        Checks all 3 models. For each invalid model:
          1. Deletes the broken file
          2. Counts how many rows tenant has
          3. If enough rows → trains tenant-specific model
          4. If not enough → falls back to foundation model

        Returns ModelPaths with the correct path for each model.
        All 3 paths are guaranteed to be valid when returned.
        """
        tenant_id_str = str(tenant_id)
        logger.info(f"Checking model readiness for tenant {tenant_id_str[:8]}...")

        # Count tenant's feature rows (used for training decision)
        row_count = await self._count_feature_rows(tenant_id)
        logger.info(f"Tenant has {row_count} feature rows available")

        # Check and fix each model
        if_path   = await self._ensure_isolation_forest(tenant_id_str, row_count)
        ae_path   = await self._ensure_autoencoder(tenant_id_str, row_count)
        lstm_path = await self._ensure_lstm(tenant_id_str, row_count)

        return ModelPaths(
            isolation_forest=if_path,
            autoencoder=ae_path,
            lstm=lstm_path,
        )


    # ─────────────────────────────────────────────
    # ISOLATION FOREST
    # ─────────────────────────────────────────────

    async def _ensure_isolation_forest(self, tenant_id: str, row_count: int) -> str:
        """
        Returns path to a valid Isolation Forest model for this tenant.
        Trains or falls back to foundation as needed.
        """
        model_path  = get_model_file_path(tenant_id, ISOLATION_FOREST_FILENAME)
        scaler_path = get_model_file_path(tenant_id, ISOLATION_FOREST_SCALER)

        # Check tenant-specific model
        result = validate_isolation_forest(model_path, scaler_path)

        if result.is_valid:
            logger.info(f"IF: tenant model valid ✅")
            return model_path

        # Model is invalid — log the reason
        logger.warning(f"IF: tenant model invalid ({result.status}: {result.reason})")

        # Delete broken files so they don't interfere
        self._delete_files([model_path, scaler_path])

        # Decide: train tenant model or use foundation?
        if row_count >= MIN_ROWS_ISOLATION_FOREST:
            logger.info(f"IF: {row_count} rows available — training tenant model...")
            success = self._train_isolation_forest(tenant_id)

            if success:
                # Validate newly trained model
                result = validate_isolation_forest(model_path, scaler_path)
                if result.is_valid:
                    logger.info(f"IF: tenant model trained and valid ✅")
                    return model_path
                else:
                    logger.error(f"IF: newly trained model also invalid — using foundation")
            else:
                logger.error(f"IF: training failed — using foundation")
        else:
            logger.info(
                f"IF: only {row_count} rows "
                f"(need {MIN_ROWS_ISOLATION_FOREST}) — using foundation model"
            )

        # Fall back to foundation model
        return self._get_foundation_isolation_forest()


    # ─────────────────────────────────────────────
    # AUTOENCODER
    # ─────────────────────────────────────────────

    async def _ensure_autoencoder(self, tenant_id: str, row_count: int) -> str | None:
        """
        Returns path to a valid Autoencoder model.
        Returns None if no model available (pipeline continues without it).
        """
        model_path     = get_model_file_path(tenant_id, AUTOENCODER_FILENAME)
        scaler_path    = get_model_file_path(tenant_id, AUTOENCODER_SCALER)
        threshold_path = get_model_file_path(tenant_id, AUTOENCODER_THRESHOLD)

        # Check tenant-specific model
        result = validate_autoencoder(model_path, scaler_path, threshold_path)

        if result.is_valid:
            logger.info(f"AE: tenant model valid ✅")
            return model_path

        logger.warning(f"AE: tenant model invalid ({result.status}: {result.reason})")

        # Delete broken files
        self._delete_files([model_path, scaler_path, threshold_path])

        # Train tenant model if enough data
        if row_count >= MIN_ROWS_AUTOENCODER:
            logger.info(f"AE: {row_count} rows — training autoencoder...")
            success = self._train_autoencoder(tenant_id)

            if success:
                result = validate_autoencoder(model_path, scaler_path, threshold_path)
                if result.is_valid:
                    logger.info(f"AE: tenant model trained and valid ✅")
                    return model_path

        # Try foundation model
        foundation_path      = get_foundation_file_path(AUTOENCODER_FILENAME)
        foundation_scaler    = get_foundation_file_path(AUTOENCODER_SCALER)
        foundation_threshold = get_foundation_file_path(AUTOENCODER_THRESHOLD)

        foundation_result = validate_autoencoder(
            foundation_path, foundation_scaler, foundation_threshold
        )

        if foundation_result.is_valid:
            logger.info(f"AE: using foundation model")
            return foundation_path

        # No autoencoder available — pipeline continues without it
        # Hybrid score will use: rule(0.5) + stat(0.5) + ae(0.0)
        logger.warning(f"AE: no model available — will skip AE scoring")
        return None


    # ─────────────────────────────────────────────
    # LSTM
    # ─────────────────────────────────────────────

    async def _ensure_lstm(self, tenant_id: str, row_count: int) -> str | None:
        """
        Returns path to valid LSTM model.
        Returns None if no model available.
        """
        model_path    = get_model_file_path(tenant_id, LSTM_FILENAME)
        scaler_path   = get_model_file_path(tenant_id, LSTM_SCALER)
        metadata_path = get_model_file_path(tenant_id, LSTM_METADATA)

        # Check tenant-specific model
        result = validate_lstm(model_path, scaler_path, metadata_path)

        if result.is_valid:
            logger.info(f"LSTM: tenant model valid ✅")
            return model_path

        logger.warning(f"LSTM: tenant model invalid ({result.status}: {result.reason})")

        # Delete broken files
        self._delete_files([model_path, scaler_path, metadata_path])

        # Train if enough data
        if row_count >= MIN_ROWS_LSTM:
            logger.info(f"LSTM: {row_count} rows — training LSTM...")
            success = self._train_lstm(tenant_id)

            if success:
                result = validate_lstm(model_path, scaler_path, metadata_path)
                if result.is_valid:
                    logger.info(f"LSTM: tenant model trained and valid ✅")
                    return model_path

        # Try foundation
        foundation_model    = get_foundation_file_path(LSTM_FILENAME)
        foundation_scaler   = get_foundation_file_path(LSTM_SCALER)
        foundation_metadata = get_foundation_file_path(LSTM_METADATA)

        foundation_result = validate_lstm(
            foundation_model, foundation_scaler, foundation_metadata
        )

        if foundation_result.is_valid:
            logger.info(f"LSTM: using foundation model")
            return foundation_model

        logger.warning(f"LSTM: no model available — will skip LSTM scoring")
        return None


    # ─────────────────────────────────────────────
    # TRAINING CALLS
    # ─────────────────────────────────────────────

    def _train_isolation_forest(self, tenant_id: str) -> bool:
        """
        Run the Isolation Forest training script as a subprocess.
        Returns True if training succeeded, False if it failed.
        """
        try:
            result = subprocess.run(
                [
                    "python",
                    "ml_training/train_isolation_forest.py",
                    "--tenant-id", tenant_id
                ],
                capture_output=True,
                text=True,
                timeout=300,  # 5 minute timeout
            )

            if result.returncode == 0:
                logger.info(f"IF training succeeded for {tenant_id[:8]}")
                return True
            else:
                logger.error(
                    f"IF training failed for {tenant_id[:8]}:\n"
                    f"{result.stderr[-500:]}"  # last 500 chars of error
                )
                return False

        except subprocess.TimeoutExpired:
            logger.error(f"IF training timed out for {tenant_id[:8]}")
            return False
        except Exception as e:
            logger.error(f"IF training exception: {e}")
            return False

    def _train_autoencoder(self, tenant_id: str) -> bool:
        """Run autoencoder training script."""
        try:
            result = subprocess.run(
                [
                    "python",
                    "ml_training/train_autoencoder.py",
                    "--tenant-id", tenant_id
                ],
                capture_output=True,
                text=True,
                timeout=600,  # 10 minutes — deep learning takes longer
            )
            if result.returncode == 0:
                logger.info(f"AE training succeeded for {tenant_id[:8]}")
                return True
            else:
                logger.error(f"AE training failed:\n{result.stderr[-500:]}")
                return False
        except Exception as e:
            logger.error(f"AE training exception: {e}")
            return False

    def _train_lstm(self, tenant_id: str) -> bool:
        """Run LSTM training script."""
        try:
            result = subprocess.run(
                [
                    "python",
                    "ml_training/train_lstm.py",
                    "--tenant-id", tenant_id
                ],
                capture_output=True,
                text=True,
                timeout=600,  # 10 minutes
            )
            if result.returncode == 0:
                logger.info(f"LSTM training succeeded for {tenant_id[:8]}")
                return True
            else:
                logger.error(f"LSTM training failed:\n{result.stderr[-500:]}")
                return False
        except Exception as e:
            logger.error(f"LSTM training exception: {e}")
            return False


    # ─────────────────────────────────────────────
    # FOUNDATION MODEL FALLBACKS
    # ─────────────────────────────────────────────

    def _get_foundation_isolation_forest(self) -> str | None:
        """
        Returns foundation IF model path if valid.
        If foundation model is also broken — deletes it and retrains it.
        """
        foundation_model  = get_foundation_file_path(ISOLATION_FOREST_FILENAME)
        foundation_scaler = get_foundation_file_path(ISOLATION_FOREST_SCALER)

        result = validate_isolation_forest(foundation_model, foundation_scaler)

        if result.is_valid:
            return foundation_model

        # Foundation is also broken — retrain foundation model
        logger.warning("Foundation IF model also invalid — retraining foundation...")
        self._delete_files([foundation_model, foundation_scaler])

        subprocess.run(
            ["python", "ml_training/train_isolation_forest.py", "--foundation"],
            capture_output=True, text=True, timeout=300
        )

        result = validate_isolation_forest(foundation_model, foundation_scaler)
        if result.is_valid:
            logger.info("Foundation IF model retrained successfully")
            return foundation_model

        # Nothing works — return None, pipeline will score without ML
        logger.error("Could not get any valid IF model — ML scoring disabled")
        return None


    # ─────────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────────

    def _delete_files(self, paths: list[str]):
        """Delete multiple files, ignoring if they don't exist."""
        for path in paths:
            if os.path.exists(path):
                os.remove(path)
                logger.info(f"Deleted: {path}")

    async def _count_feature_rows(self, tenant_id: UUID) -> int:
        """Count how many feature rows this tenant has."""
        try:
            return await self.feature_repo.count_by_tenant(tenant_id)
        except Exception:
            return 0


# ─────────────────────────────────────────────────────────────
# MODEL PATHS RESULT
# ─────────────────────────────────────────────────────────────

class ModelPaths:
    """
    Returned by ensure_all_models_ready().
    Contains the correct path for each model.
    None means that model is not available — scoring skips it.
    """
    def __init__(
        self,
        isolation_forest: str | None,
        autoencoder: str | None,
        lstm: str | None,
    ):
        self.isolation_forest = isolation_forest
        self.autoencoder      = autoencoder
        self.lstm             = lstm

    def has_isolation_forest(self) -> bool:
        return self.isolation_forest is not None

    def has_autoencoder(self) -> bool:
        return self.autoencoder is not None

    def has_lstm(self) -> bool:
        return self.lstm is not None

    def summary(self) -> dict:
        return {
            "isolation_forest": "tenant" if self.isolation_forest and "foundation" not in self.isolation_forest
                                else "foundation" if self.isolation_forest else "unavailable",
            "autoencoder":      "tenant" if self.autoencoder and "foundation" not in self.autoencoder
                                else "foundation" if self.autoencoder else "unavailable",
            "lstm":             "tenant" if self.lstm and "foundation" not in self.lstm
                                else "foundation" if self.lstm else "unavailable",
        }
```

---

### Step 4 — Update Pipeline Route (`api/v1/pipeline.py`)

Add the model readiness check BEFORE triggering analysis.

```python
@router.post("/analyze", response_model=APIResponse[dict])
async def run_pipeline(
    body: PipelineRequest,
    readiness_service: ModelReadinessService = Depends(get_model_readiness_service),
    investigator: InvestigatorAgent = Depends(get_investigator_agent),
    request: Request,
    background_tasks: BackgroundTasks,
):
    """
    Trigger anomaly detection pipeline for a tenant.

    Flow:
    1. Check all 3 models — train if needed
    2. Run investigator agent on all transactions
    3. Return summary
    """
    tenant_id = UUID(body.tenant_id)

    # ── STEP 1: Ensure all models are ready ──────────────────
    # This is the new step — runs BEFORE any scoring
    logger.info(f"Checking model readiness for tenant {str(tenant_id)[:8]}...")

    model_paths = await readiness_service.ensure_all_models_ready(tenant_id)

    logger.info(f"Models ready: {model_paths.summary()}")

    # ── STEP 2: Run pipeline with valid models ────────────────
    background_tasks.add_task(
        run_full_pipeline,
        tenant_id=tenant_id,
        model_paths=model_paths,
        investigator=investigator,
    )

    return success_response(
        {
            "status": "started",
            "models": model_paths.summary(),
            "message": "Analysis started. Check dashboard for results."
        },
        request.state.request_id
    )
```

---

### Step 5 — Update InvestigatorAgent to Use ModelPaths

The agent now receives `model_paths` and loads accordingly.

```python
# In agents/investigator_agent.py

def _execute_tools(
    self,
    features: dict,
    tenant_id: UUID,
    model_paths: ModelPaths      # ← new parameter
) -> dict:
    """
    Run all available tools.
    Skip tools whose models are unavailable.
    """
    results = {}

    # Rule engine — always runs (no model needed)
    results["rule"] = self.rule_tool.run(features)

    # Statistical engine — always runs (no model needed)
    results["stat"] = self.stat_tool.run(features)

    # Isolation Forest — only if model available
    if model_paths.has_isolation_forest():
        self.ml_tool.set_model_path(model_paths.isolation_forest)
        results["ml"] = self.ml_tool.run(features)
    else:
        results["ml"] = ToolResult(
            score=0.5, is_anomaly=False, confidence=0.0,
            raw_output={"status": "model_unavailable"}
        )

    # Autoencoder — only if model available
    if model_paths.has_autoencoder():
        self.ae_tool.set_model_path(model_paths.autoencoder)
        results["autoencoder"] = self.ae_tool.run(features)
    else:
        results["autoencoder"] = ToolResult(
            score=0.5, is_anomaly=False, confidence=0.0,
            raw_output={"status": "model_unavailable"}
        )

    # LSTM — only if model available
    if model_paths.has_lstm():
        self.lstm_tool.set_model_path(model_paths.lstm)
        results["lstm"] = self.lstm_tool.run(features, tenant_id=tenant_id)
    else:
        results["lstm"] = ToolResult(
            score=0.5, is_anomaly=False, confidence=0.0,
            raw_output={"status": "model_unavailable"}
        )

    return results
```

---

### Step 6 — Update Hybrid Scoring for Missing Models

When a model is unavailable, redistribute its weight to the others.

```python
# In agents/investigator_agent.py

def _compute_hybrid_score(
    self,
    tool_results: dict,
    model_paths: ModelPaths
) -> tuple[float, str]:
    """
    Compute weighted hybrid score.
    If any model is unavailable, redistribute its weight.
    """

    # Start with base weights
    weights = {
        "rule":        0.30,
        "stat":        0.25,
        "ml":          0.20,   # Isolation Forest
        "autoencoder": 0.15,
        "lstm":        0.10,
    }

    # Zero out weights for unavailable models
    if not model_paths.has_isolation_forest():
        weights["ml"] = 0.0
    if not model_paths.has_autoencoder():
        weights["autoencoder"] = 0.0
    if not model_paths.has_lstm():
        weights["lstm"] = 0.0

    # Normalize remaining weights to sum to 1.0
    total = sum(weights.values())
    if total > 0:
        weights = {k: v / total for k, v in weights.items()}

    # Compute weighted score
    hybrid = (
        weights["rule"]        * tool_results["rule"].score +
        weights["stat"]        * tool_results["stat"].score +
        weights["ml"]          * tool_results["ml"].score +
        weights["autoencoder"] * tool_results["autoencoder"].score +
        weights["lstm"]        * tool_results["lstm"].score
    ) * 100

    # Classify risk level
    if hybrid >= 70:
        risk_level = "High"
    elif hybrid >= 40:
        risk_level = "Medium"
    else:
        risk_level = "Low"

    return round(hybrid, 2), risk_level
```

---

### Step 7 — Update DI Container (`api/dependencies.py`)

Register the new service:

```python
def get_model_readiness_service(
    feature_repo = Depends(get_feature_repo),
    txn_repo     = Depends(get_transaction_repo),
) -> ModelReadinessService:
    return ModelReadinessService(
        feature_repo=feature_repo,
        transaction_repo=txn_repo,
    )
```

---

### Step 8 — Update All Three Training Scripts

Each training script must accept `--tenant-id` AND `--foundation` flags.

Add this argument parser block to the TOP of each script:

```python
# Add to: train_isolation_forest.py, train_autoencoder.py, train_lstm.py

import argparse
import sys

parser = argparse.ArgumentParser()
parser.add_argument(
    "--tenant-id",
    type=str,
    help="UUID of tenant to train model for"
)
parser.add_argument(
    "--foundation",
    action="store_true",
    help="Train the shared foundation model using all tenant data"
)
args = parser.parse_args()

# Validate arguments
if not args.tenant_id and not args.foundation:
    print("ERROR: Must provide either --tenant-id or --foundation")
    sys.exit(1)

if args.foundation:
    tenant_id    = None
    output_dir   = get_foundation_file_path("")
    experiment   = "foundation-model"
    # Load ALL tenants data for foundation
else:
    tenant_id    = args.tenant_id
    output_dir   = get_tenant_artifact_path(tenant_id)
    experiment   = f"tenant-{tenant_id}"
    # Load ONLY this tenant's data

# Create output directory
os.makedirs(output_dir, exist_ok=True)
```

---

## 3. 🎨 Frontend Plan

### Update Pipeline Trigger Response UI

When user clicks "Run Analysis", show model status before results:

```
┌─────────────────────────────────────────────────────┐
│  🤖 Preparing Models...                             │
│                                                     │
│  Isolation Forest   ✅ Tenant model ready           │
│  Autoencoder        ⚙️  Training... (first time)    │
│  LSTM               ✅ Foundation model             │
│                                                     │
│  Analysis will start automatically when ready.      │
└─────────────────────────────────────────────────────┘
```

Then transitions to:
```
┌─────────────────────────────────────────────────────┐
│  ⚙️  Analysis Running...                            │
│                                                     │
│  Transactions analyzed: 450 / 1500                 │
│  ████████████░░░░░░░░  30%                         │
└─────────────────────────────────────────────────────┘
```

**New component:** `src/components/pipeline/ModelReadinessStatus.tsx`

```typescript
interface ModelReadinessStatusProps {
  models: {
    isolation_forest: "tenant" | "foundation" | "training" | "unavailable"
    autoencoder:      "tenant" | "foundation" | "training" | "unavailable"
    lstm:             "tenant" | "foundation" | "training" | "unavailable"
  }
}
```

Status icons:
- `tenant` → ✅ green "Your model"
- `foundation` → 🔵 blue "Shared model"
- `training` → ⚙️ amber spinner "Training..."
- `unavailable` → ⚠️ gray "Skipped"

---

## 4. 🔄 Integration Flow

```
User clicks "Run Analysis"
      ↓
POST /api/v1/pipeline/analyze
      ↓
ModelReadinessService.ensure_all_models_ready(tenant_id)
      ↓
  Check Isolation Forest:
    validate_isolation_forest(tenant_path, scaler_path)
    → "incompatible_dtype" (your current error)
    → delete broken files
    → tenant has 5 rows < 50 minimum
    → fall back to foundation model
    → validate foundation → valid ✅

  Check Autoencoder:
    validate_autoencoder(tenant_path, ...)
    → "missing" (never trained)
    → tenant has 5 rows < 100 minimum
    → fall back to foundation
    → validate foundation → valid ✅

  Check LSTM:
    validate_lstm(tenant_path, ...)
    → "missing" (never trained)
    → tenant has 5 rows < 150 minimum
    → fall back to foundation
    → validate foundation → valid ✅
      ↓
ModelPaths returned:
  isolation_forest: "artifacts/foundation/isolation_forest.joblib"
  autoencoder:      "artifacts/foundation/autoencoder.pt"
  lstm:             "artifacts/foundation/lstm_forecaster.pt"
      ↓
InvestigatorAgent runs with foundation models
Scores every transaction (no crash)
      ↓
When tenant uploads more data and hits thresholds:
  IF  → trains at 50 rows
  AE  → trains at 100 rows
  LSTM → trains at 150 rows
  → Each switches from foundation to tenant model automatically
```

---

## 5. ⚠️ Common Mistakes to Avoid

1. **Not deleting the broken file before retraining** — if you retrain without deleting,
   the old broken file may still be loaded (OS file caching); always delete first

2. **Not validating the newly trained model** — training can succeed (exit code 0)
   but produce a corrupted file; always re-validate after training before using

3. **Setting MIN_ROWS too high for initial testing** — set to 50/100/150 for dev,
   increase to 500/1000/2000 for production; otherwise new tenants wait forever

4. **Running training synchronously on the main API thread** — training can take
   5-10 minutes; use subprocess with timeout so it does not block the API server

5. **Not redistributing weights when models are unavailable** — if LSTM is unavailable
   and you still multiply its weight by 0.5 neutral score, the hybrid score is wrong;
   always renormalize weights to sum to 1.0

---

## 6. ✅ Definition of Done

- [ ] `model_validator.py` correctly detects the dtype incompatibility error
- [ ] `validate_isolation_forest()` returns `"incompatible_dtype"` on your broken model
- [ ] Broken model files are deleted before retraining
- [ ] Foundation model used when tenant has fewer rows than threshold
- [ ] Pipeline runs WITHOUT crash when no tenant models exist
- [ ] Pipeline runs WITHOUT crash when models are corrupted
- [ ] After tenant uploads enough data, tenant-specific model trains automatically
- [ ] Hybrid scoring redistributes weights when models are unavailable
- [ ] `ModelReadinessStatus` component shows correct status in UI
- [ ] All 3 training scripts accept `--tenant-id` and `--foundation` flags
- [ ] Celery logs clearly show which model type is being used for each tenant
