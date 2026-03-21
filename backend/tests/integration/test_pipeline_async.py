import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
from app.main import app
from app.api.dependencies import get_current_tenant
from uuid import uuid4

def test_trigger_full_pipeline_success():
    # Arrange
    tenant_id = uuid4()
    app.dependency_overrides[get_current_tenant] = lambda: tenant_id
    
    with patch('app.api.v1.pipeline.run_full_pipeline_task') as mock_task:
        mock_task.delay.return_value = MagicMock(id="test_job_id")
        
        client = TestClient(app)
        
        # Act
        response = client.post(
            "/api/v1/pipeline/run",
            headers={"Authorization": "Bearer test_token"}
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["data"]["job_id"] == "test_job_id"
        mock_task.delay.assert_called_once_with(str(tenant_id))
    
    app.dependency_overrides = {}

def test_get_job_status_progress():
    # Arrange
    tenant_id = uuid4()
    app.dependency_overrides[get_current_tenant] = lambda: tenant_id
    
    with patch('app.api.v1.pipeline.AsyncResult') as mock_result_cls:
        mock_result = mock_result_cls.return_value
        mock_result.status = 'PROGRESS'
        mock_result.info = {"progress": 45, "message": "Analyzing..."}
        
        client = TestClient(app)
        
        # Act
        response = client.get(
            "/api/v1/pipeline/status/test_job_id",
            headers={"Authorization": "Bearer test_token"}
        )
        
        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["data"]["status"] == 'PROGRESS'
        assert data["data"]["progress"] == 45
        assert data["data"]["message"] == "Analyzing..."
    
    app.dependency_overrides = {}
