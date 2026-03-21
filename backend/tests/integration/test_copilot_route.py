import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, MagicMock
from app.main import app
from app.api.dependencies import get_sql_copilot_agent, get_current_tenant
from uuid import uuid4

def test_chat_with_copilot_integration():
    # Arrange
    mock_agent = AsyncMock()
    tenant_id = uuid4()
    
    mock_agent.run.return_value = MagicMock(
        success=True,
        output={
            "answer": "Test answer",
            "sql": "SELECT * FROM transactions",
            "results": [{"id": 1}],
            "total_count": 1
        }
    )
    
    app.dependency_overrides[get_sql_copilot_agent] = lambda: mock_agent
    app.dependency_overrides[get_current_tenant] = lambda: tenant_id
    
    client = TestClient(app)
    
    # Act
    response = client.post(
        "/api/v1/copilot/chat",
        json={"question": "Show me everything", "history": []},
        headers={"Authorization": "Bearer test_token"}
    )
    
    # Assert
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["answer"] == "Test answer"
    assert data["data"]["sql_used"] == "SELECT * FROM transactions"
    assert mock_agent.run.called
    
    app.dependency_overrides = {}
