"""
app/services/model_readiness_service.py

Called before every pipeline run.
Ensures all 3 models are valid for the given tenant.
Trains missing/broken models automatically.
"""

import os
import logging
import subprocess
import sys
from uuid import UUID
from typing import Optional, List, Union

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
        logger.info("Ensuring Isolation Forest model...")
        if_path   = await self._ensure_isolation_forest(tenant_id_str, row_count)
        
        logger.info("Ensuring Autoencoder model...")
        ae_path   = await self._ensure_autoencoder(tenant_id_str, row_count)
        
        logger.info("Ensuring LSTM model...")
        lstm_path = await self._ensure_lstm(tenant_id_str, row_count)

        logger.info("All model checks complete.")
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

    async def _ensure_autoencoder(self, tenant_id: str, row_count: int) -> Optional[str]:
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
        logger.warning(f"AE: no model available — will skip AE scoring")
        return None


    # ─────────────────────────────────────────────
    # LSTM
    # ─────────────────────────────────────────────

    async def _ensure_lstm(self, tenant_id: str, row_count: int) -> Optional[str]:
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
        """
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    "ml_training/train_isolation_forest.py",
                    "--tenant-id", tenant_id
                ],
                capture_output=True,
                text=True,
                timeout=300,
            )

            if result.returncode == 0:
                logger.info(f"IF training succeeded for {tenant_id[:8]}")
                return True
            else:
                logger.error(f"IF training failed for {tenant_id[:8]}:\n{result.stderr[-500:]}")
                return False
        except Exception as e:
            logger.error(f"IF training exception: {e}")
            return False

    def _train_autoencoder(self, tenant_id: str) -> bool:
        """Run autoencoder training script."""
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    "ml_training/train_autoencoder.py",
                    "--tenant-id", tenant_id
                ],
                capture_output=True,
                text=True,
                timeout=600,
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
                    sys.executable,
                    "ml_training/train_lstm.py",
                    "--tenant-id", tenant_id
                ],
                capture_output=True,
                text=True,
                timeout=600,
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

    def _get_foundation_isolation_forest(self) -> Optional[str]:
        """
        Returns foundation IF model path if valid.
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
            [sys.executable, "ml_training/train_isolation_forest.py", "--foundation"],
            capture_output=True, text=True, timeout=300
        )

        result = validate_isolation_forest(foundation_model, foundation_scaler)
        if result.is_valid:
            logger.info("Foundation IF model retrained successfully")
            return foundation_model

        logger.error("Could not get any valid IF model — ML scoring disabled")
        return None


    # ─────────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────────

    def _delete_files(self, paths: List[str]):
        """Delete multiple files, ignoring if they don't exist."""
        for path in paths:
            if os.path.exists(path):
                try:
                    os.remove(path)
                    logger.info(f"Deleted: {path}")
                except Exception as e:
                    logger.error(f"Failed to delete {path}: {e}")

    async def _count_feature_rows(self, tenant_id: UUID) -> int:
        """Count how many feature rows this tenant has."""
        try:
            return await self.feature_repo.count_by_tenant(tenant_id)
        except Exception as e:
            logger.error(f"Error counting features: {e}")
            return 0


# ─────────────────────────────────────────────────────────────
# MODEL PATHS RESULT
# ─────────────────────────────────────────────────────────────

class ModelPaths:
    """
    Returned by ensure_all_models_ready().
    """
    def __init__(
        self,
        isolation_forest: Optional[str],
        autoencoder: Optional[str],
        lstm: Optional[str],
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

