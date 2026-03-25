import os
import subprocess
import logging
from uuid import UUID
from app.core.interfaces.repo_interface import IFeedbackRepo
from app.config import settings

logger = logging.getLogger(__name__)

class ModelRetrainer:
    def __init__(self, feedback_repo: IFeedbackRepo):
        self._feedback_repo = feedback_repo

    async def check_and_trigger_retraining(self, tenant_id: UUID, force: bool = False):
        """
        Triggers retraining scripts if enough new feedback is collected.
        """
        count = await self._feedback_repo.get_unprocessed_count(tenant_id)
        
        # Trigger threshold: 50 new feedback items
        threshold = 50
        if count >= threshold or force:
            logger.info(f"Retrainer: Triggering retraining for tenant {tenant_id} ({count} items)")
            
            # Run training scripts as subprocesses
            # In a real prod environment, this would be a separate worker queue
            scripts = [
                "ml_training/train_isolation_forest.py",
                "ml_training/train_autoencoder.py",
                "ml_training/train_prophet.py",
                "ml_training/train_kmeans.py"
            ]
            
            for script in scripts:
                try:
                    logger.info(f"Retrainer: Running {script}...")
                    # We run this detached or via a shell call for simplicity here
                    subprocess.Popen([settings.PYTHON_EXECUTABLE or "python", script], 
                                     env=os.environ.copy())
                except Exception as e:
                    logger.error(f"Retrainer: Failed to launch {script}: {e}")
            
            # Mark processed
            await self._feedback_repo.mark_processed(tenant_id)
            return True
            
        return False
