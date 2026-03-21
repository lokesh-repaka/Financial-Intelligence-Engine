import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, MagicMock
from app.main import app
from app.api.dependencies import get_tenant_repo, require_auth
from uuid import uuid4
from fastapi import Depends

def test_require_auth_fails_without_header():
    # Let's add a temporary protected route
    @app.get("/api/v1/test-protected")
    async def test_protected(tenant_id = Depends(require_auth)):
        return {"status": "ok", "tenant_id": str(tenant_id)}

    client = TestClient(app)
    response = client.get("/api/v1/test-protected")
    assert response.status_code == 403 

@pytest.mark.asyncio
async def test_auth_with_api_key():
    tenant_id = uuid4()
    mock_tenant = MagicMock()
    mock_tenant.id = tenant_id
    mock_tenant.is_active = True
    
    mock_repo = AsyncMock()
    mock_repo.get_by_api_key.return_value = mock_tenant
    
    app.dependency_overrides[get_tenant_repo] = lambda: mock_repo
    
    client = TestClient(app)
    # Re-use the route added above
    response = client.get("/api/v1/test-protected", headers={"Authorization": "Bearer test_key"})
    
    assert response.status_code == 200
    assert response.json()["tenant_id"] == str(tenant_id)
    mock_repo.get_by_api_key.assert_called_once_with("test_key")
    
    app.dependency_overrides = {}
