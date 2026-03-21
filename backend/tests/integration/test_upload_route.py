import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, MagicMock
from app.main import app
from app.api.dependencies import get_ingestion_agent, get_current_tenant
from uuid import uuid4
import io

@pytest.mark.asyncio
async def test_upload_csv_route_integration():
    # Arrange
    mock_agent = AsyncMock()
    tenant_id = uuid4()
    
    mock_agent.run.return_value = MagicMock(
        success=True,
        output={
            "job_id": "job123",
            "status": "ingested",
            "row_count": 10,
            "column_mapping": {"Amount": "amount"},
            "validation_errors": [],
            "unmapped_columns": []
        }
    )
    
    app.dependency_overrides[get_ingestion_agent] = lambda: mock_agent
    app.dependency_overrides[get_current_tenant] = lambda: tenant_id
    
    client = TestClient(app)
    
    # Act
    csv_content = "Amount\n100.0"
    # Use BytesIO instead of StringIO
    files = {"file": ("test.csv", io.BytesIO(csv_content.encode()), "text/csv")}
    # We must use Bearer token even if it's overriden
    response = client.post("/api/v1/upload/csv", files=files, headers={"Authorization": "Bearer test_key"})
    
    # Assert
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["data"]["row_count"] == 10
    assert mock_agent.run.called
    
    app.dependency_overrides = {}
