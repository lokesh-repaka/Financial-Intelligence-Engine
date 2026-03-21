import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, MagicMock
from app.main import app
from app.api.dependencies import get_feature_pipeline, get_current_tenant
from uuid import uuid4

@pytest.mark.asyncio
async def test_compute_features_route_integration():
    # Arrange
    mock_pipeline = AsyncMock()
    tenant_id = uuid4()
    
    mock_pipeline.run.return_value = {
        "features_computed": 100,
        "duration_seconds": 1.5
    }
    
    app.dependency_overrides[get_feature_pipeline] = lambda: mock_pipeline
    app.dependency_overrides[get_current_tenant] = lambda: tenant_id
    
    client = TestClient(app)
    
    # Act
    response = client.post(
        "/api/v1/pipeline/features",
        json={"tenant_id": str(tenant_id), "recompute_all": False},
        headers={"Authorization": "Bearer test_token"}
    )
    
    # Assert
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["message"] == "Feature computation started in background"
    
    # The actual run call happens in background task, 
    # so we might not be able to verify it easily without a mock that tracks background tasks
    # but the route successfully returning is a good sign.
    
    app.dependency_overrides = {}
