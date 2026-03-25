import pytest
from httpx import AsyncClient
from unittest.mock import MagicMock, patch
from app.main import app
from app.config import settings

@pytest.fixture
def mock_mlflow_client():
    with patch("app.api.v1.models.MlflowClient") as mock:
        yield mock.return_value

@pytest.mark.asyncio
async def test_list_models(mock_mlflow_client):
    mock_model = MagicMock()
    mock_model.name = "IsolationForest"
    mock_version = MagicMock()
    mock_version.version = "1"
    mock_version.current_stage = "Production"
    mock_version.run_id = "run_123"
    mock_model.latest_versions = [mock_version]
    
    mock_mlflow_client.search_registered_models.return_value = [mock_model]
    
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.get(f"{settings.API_V1_STR}/models/")
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == "IsolationForest"
    assert data[0]["latest_versions"][0]["version"] == "1"

@pytest.mark.asyncio
async def test_list_model_versions(mock_mlflow_client):
    mock_version = MagicMock()
    mock_version.version = "1"
    mock_version.current_stage = "Staging"
    mock_version.run_id = "run_123"
    mock_version.creation_timestamp = 123456789
    mock_version.status = "READY"
    
    mock_mlflow_client.search_model_versions.return_value = [mock_version]
    
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.get(f"{settings.API_V1_STR}/models/IsolationForest/versions")
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["version"] == "1"
    assert data[0]["stage"] == "Staging"

@pytest.mark.asyncio
@patch("app.api.dependencies.reload_isolation_forest")
async def test_promote_model_version(mock_reload, mock_mlflow_client):
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post(
            f"{settings.API_V1_STR}/models/IsolationForest/promote",
            json={"version": "1", "stage": "Production"}
        )
    
    assert response.status_code == 200
    assert response.json()["status"] == "success"
    mock_mlflow_client.transition_model_version_stage.assert_called_once_with(
        name="IsolationForest",
        version="1",
        stage="Production",
        archive_existing_versions=True
    )
    assert mock_reload.called

@pytest.mark.asyncio
@patch("app.api.dependencies.reload_isolation_forest")
async def test_rollback_model(mock_reload, mock_mlflow_client):
    v1 = MagicMock(version="1", current_stage="Archived")
    v2 = MagicMock(version="2", current_stage="Production")
    mock_mlflow_client.search_model_versions.return_value = [v1, v2]
    
    async with AsyncClient(app=app, base_url="http://test") as ac:
        response = await ac.post(f"{settings.API_V1_STR}/models/IsolationForest/rollback")
    
    assert response.status_code == 200
    assert response.json()["rolled_back_to"] == "1"
    
    # Verify transitions
    assert mock_mlflow_client.transition_model_version_stage.call_count == 2
    assert mock_reload.called
