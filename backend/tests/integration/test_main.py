from fastapi.testclient import TestClient
from unittest.mock import AsyncMock
from app.main import app
from app.api.dependencies import get_tenant_repo
from app.infrastructure.database.session import get_db

def test_read_main():
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to Financial Intelligence Engine API", "version": "1.0.0"}

def test_health_check_mocks_repo():
    # Arrange: Override the dependency to use a mock repository
    mock_repo = AsyncMock()
    app.dependency_overrides[get_tenant_repo] = lambda: mock_repo
    
    # We also mock get_db to avoid real DB connection
    app.dependency_overrides[get_db] = lambda: AsyncMock()
    
    client = TestClient(app)
    
    # Act
    response = client.get("/health")
    
    # Assert
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    
    # Cleanup
    app.dependency_overrides = {}
