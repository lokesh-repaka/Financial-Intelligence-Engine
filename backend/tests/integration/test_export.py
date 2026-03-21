import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, MagicMock, patch
from app.main import app
from app.api.dependencies import get_dashboard_service, get_report_service, get_current_tenant
from uuid import uuid4
from datetime import date

def test_export_anomalies_csv_success():
    # Arrange
    tenant_id = uuid4()
    app.dependency_overrides[get_current_tenant] = lambda: tenant_id
    
    mock_service = AsyncMock()
    mock_service.get_all_anomalies_for_export.return_value = [
        {"date": "2023-01-01", "transaction_id": "t1", "user_id": "u1", "vendor_id": "v1", "amount": 100.0, "hybrid_score": 80.0, "risk_level": "High", "confidence": 0.9, "agent_narrative": "Test"}
    ]
    app.dependency_overrides[get_dashboard_service] = lambda: mock_service
    
    client = TestClient(app)
    
    # Act
    response = client.get("/api/v1/anomalies/export/csv", headers={"Authorization": "Bearer test"})
    
    # Assert
    assert response.status_code == 200
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert "attachment; filename=anomalies_export.csv" in response.headers["content-disposition"]
    assert "transaction_id,user_id" in response.text
    
    app.dependency_overrides = {}

def test_export_report_pdf_success():
    # Arrange
    tenant_id = uuid4()
    app.dependency_overrides[get_current_tenant] = lambda: tenant_id
    
    mock_report_service = AsyncMock()
    mock_report_data = MagicMock()
    mock_report_data.model_dump.return_value = {"report_date": "2023-01-01", "total_transactions": 10}
    mock_report_service.get_daily_report.return_value = mock_report_data
    # Use side_effect or return_value on a normal mock for sync methods on an AsyncMock object
    mock_report_service.generate_pdf_report = MagicMock(return_value=b"%PDF-1.4 test content")
    
    app.dependency_overrides[get_report_service] = lambda: mock_report_service
    
    client = TestClient(app)
    
    # Act
    response = client.get("/api/v1/reports/export/pdf?type=daily&date=2023-01-01", headers={"Authorization": "Bearer test"})
    
    # Assert
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert b"%PDF" in response.content
    
    app.dependency_overrides = {}
