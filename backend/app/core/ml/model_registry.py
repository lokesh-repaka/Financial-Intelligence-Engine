import os
import json
import logging
from typing import Optional, Dict, Any
from uuid import UUID
from app.config import settings

logger = logging.getLogger(__name__)

class TenantModelRegistry:
    def __init__(self, root_dir: str = settings.MODEL_ARTIFACTS_ROOT):
        self.root_dir = root_dir
        os.makedirs(self.root_dir, exist_ok=True)
        # Ensure foundation directory exists
        os.makedirs(os.path.join(self.root_dir, "foundation"), exist_ok=True)

    def get_model_path(self, tenant_id: UUID, model_type: str, filename: str) -> str:
        """
        Returns the absolute path to a tenant's model file.
        Falls back to foundation if tenant model doesn't exist.
        """
        tenant_path = os.path.join(self.root_dir, str(tenant_id), filename)
        if os.path.exists(tenant_path):
            return tenant_path
        
        # Fallback to foundation
        return os.path.join(self.root_dir, "foundation", filename)

    def get_metadata(self, tenant_id: UUID) -> Dict[str, Any]:
        """
        Loads metadata for a tenant's models.
        """
        metadata_path = os.path.join(self.root_dir, str(tenant_id), "metadata.json")
        if os.path.exists(metadata_path):
            with open(metadata_path, 'r') as f:
                return json.load(f)
        
        return {"status": "using_foundation", "version": "1.0.0"}

    def save_metadata(self, tenant_id: UUID, metadata: Dict[str, Any]):
        tenant_dir = os.path.join(self.root_dir, str(tenant_id))
        os.makedirs(tenant_dir, exist_ok=True)
        metadata_path = os.path.join(tenant_dir, "metadata.json")
        with open(metadata_path, 'w') as f:
            json.dump(metadata, f, indent=2)

    def get_active_model_alias(self, model_name: str) -> str:
        """
        In a production setup with MLflow, this would resolve 'Production' 
        to a specific version. For this fix, we're shifting toward per-tenant
        local storage while still supporting the concept of MLflow aliases.
        """
        return f"models:/{model_name}/Production"

model_registry = TenantModelRegistry()
