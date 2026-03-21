import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, MagicMock
from app.main import app
from app.api.dependencies import get_investigator_agent, get_current_tenant, get_transaction_repo
from uuid import uuid4

@pytest.mark.asyncio
async def test_analyze_transactions_route_integration():
    # Arrange
    mock_agent = AsyncMock()
    mock_txn_repo = AsyncMock()
    tenant_id = uuid4()
    
    mock_agent.run.return_value = MagicMock(
        success=True,
        output={"risk_level": "High"}
    )
    
    txn_ids = [uuid4(), uuid4()]
    mock_txn_repo.get_unanalyzed_ids.return_value = txn_ids
    
    app.dependency_overrides[get_investigator_agent] = lambda: mock_agent
    app.dependency_overrides[get_transaction_repo] = lambda: mock_txn_repo
    app.dependency_overrides[get_current_tenant] = lambda: tenant_id
    
    client = TestClient(app)
    
    # Act
    response = client.post(
        "/api/v1/pipeline/analyze",
        json={"tenant_id": str(tenant_id), "dry_run": True},
        headers={"Authorization": "Bearer test_token"}
    )
    
    # Assert
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["analyzed"] == 2
    assert data["data"]["high"] == 2
    assert mock_agent.run.call_count == 2
    
    app.dependency_overrides = {}
