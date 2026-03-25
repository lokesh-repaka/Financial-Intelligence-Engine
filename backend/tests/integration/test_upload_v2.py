import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, MagicMock
from app.main import app
from app.api.dependencies import (
    get_ingestion_agent, 
    get_current_tenant, 
    get_feature_pipeline,
    get_transaction_repo
)
from uuid import uuid4
import io
import json
from datetime import datetime
from app.domain.schemas.upload import MappingResult

@pytest.mark.asyncio
async def test_upload_v2_flow():
    # Arrange
    mock_agent = AsyncMock()
    mock_repo = AsyncMock()
    mock_pipeline = MagicMock()
    tenant_id = uuid4()
    
    # Mock LLM mapping
    mock_agent.map_columns_fast.return_value = MappingResult(
        mapping={
            "TXN_ID": "transaction_id",
            "Val": "amount",
            "When": "date",
            "Who": "user_id"
        },
        confidence=0.9,
        reasoning="Matched based on content and headers"
    )
    
    mock_repo.bulk_insert.return_value = 3 # 3 rows inserted
    
    app.dependency_overrides[get_ingestion_agent] = lambda: mock_agent
    app.dependency_overrides[get_current_tenant] = lambda: tenant_id
    app.dependency_overrides[get_transaction_repo] = lambda: mock_repo
    app.dependency_overrides[get_feature_pipeline] = lambda: mock_pipeline
    
    client = TestClient(app)
    
    # --- PHASE 1: UPLOAD & PREPROCESS ---
    
    # CSV with: 
    # 1. Normal row
    # 2. European amount format
    # 3. Missing user_id (optional)
    # 4. Missing transaction_id (critical - should be excluded)
    csv_content = """TXN_ID,Val,When,Who
T1,100.50,2026-03-18,U1
T2,"1.234,56",18/03/2026,U2
T3,50.00,2026-03-18,
,75.00,2026-03-18,U4
"""
    files = {"file": ("test.csv", io.BytesIO(csv_content.encode()), "text/csv")}
    response = client.post("/api/v1/upload/csv", files=files, headers={"Authorization": "Bearer test_key"})
    
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    report = data["data"]
    
    assert report["original_row_count"] == 4
    assert report["processed_row_count"] == 3 # 3 valid, 1 excluded (missing ID)
    assert report["excluded_row_count"] == 1
    
    session_id = report["session_id"]
    assert session_id is not None
    
    # Check if European amount was cleaned
    # Row 1 (T2) should have amount 1234.56
    preview = report["preview_rows"]
    t2_row = next(r for r in preview if r["transaction_id"] == "T2")
    assert t2_row["amount"] == 1234.56
    
    # Check if missing user_id was filled
    t3_row = next(r for r in preview if r["transaction_id"] == "T3")
    assert t3_row["user_id"] == "UNKNOWN"

    # --- PHASE 2: CONFIRM UPLOAD ---
    
    confirm_req = {
        "row_edits": [
            {"row_index": 2, "field": "user_id", "new_value": "FIXED_U3"}
        ],
        "include_flagged": True
    }
    
    response = client.post(f"/api/v1/upload/confirm/{session_id}", json=confirm_req, headers={"Authorization": "Bearer test_key"})
    
    assert response.status_code == 200
    confirm_data = response.json()
    assert confirm_data["success"] is True
    assert confirm_data["data"]["row_count"] == 3
    
    # Verify bulk_insert was called with correct data
    assert mock_repo.bulk_insert.called
    inserted_records = mock_repo.bulk_insert.call_args[0][0]
    assert len(inserted_records) == 3
    
    # Check the edit was applied
    # Note: the row_index 2 in confirm_req corresponds to T3 in df_std
    # (T1=0, T2=1, T3=2, excluded_row=3)
    t3_inserted = next(r for r in inserted_records if r["transaction_id"] == "T3")
    assert t3_inserted["user_id"] == "FIXED_U3"
    
    app.dependency_overrides = {}
