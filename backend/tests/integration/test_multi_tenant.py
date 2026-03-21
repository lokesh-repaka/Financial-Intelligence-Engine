import pytest
from fastapi.testclient import TestClient
from fastapi import Depends
from unittest.mock import AsyncMock, MagicMock
from app.main import app
from app.api.dependencies import get_tenant_repo, get_db, get_tenant_db
from uuid import uuid4

@pytest.mark.asyncio
async def test_tenant_db_sets_local_variable():
    tenant_id = uuid4()
    mock_db = AsyncMock()
    
    # Act
    await get_tenant_db(db=mock_db, tenant_id=tenant_id)
    
    # Assert
    mock_db.execute.assert_called_once()
    args, kwargs = mock_db.execute.call_args
    # args[0] is the text object, args[1] is the params dict if passed as positional
    assert "SET LOCAL app.current_tenant_id" in str(args[0])
    assert args[1]["tid"] == str(tenant_id)

@pytest.mark.asyncio
async def test_repository_uses_tenant_db():
    tenant_id = uuid4()
    mock_tenant = MagicMock()
    mock_tenant.id = tenant_id
    mock_tenant.is_active = True
    
    mock_tenant_repo = AsyncMock()
    mock_tenant_repo.get_by_api_key.return_value = mock_tenant
    
    mock_db = AsyncMock()
    
    # Override dependencies
    app.dependency_overrides[get_tenant_repo] = lambda: mock_tenant_repo
    app.dependency_overrides[get_db] = lambda: mock_db
    
    # We need to add the route to a router or app before testing
    @app.get("/api/v1/test-tenant-db-integration")
    async def test_route(db = Depends(get_tenant_db)):
        return {"status": "ok"}
    
    client = TestClient(app)
    response = client.get("/api/v1/test-tenant-db-integration", headers={"Authorization": "Bearer test_key"})
    
    assert response.status_code == 200
    assert mock_db.execute.called
    
    app.dependency_overrides = {}
