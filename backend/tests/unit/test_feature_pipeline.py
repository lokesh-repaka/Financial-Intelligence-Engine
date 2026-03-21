import pytest
import pandas as pd
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from datetime import datetime, timedelta
from app.services.feature_pipeline import FeaturePipeline

@pytest.mark.asyncio
async def test_feature_pipeline_run_success():
    # Arrange
    mock_txn_repo = AsyncMock()
    mock_feature_repo = AsyncMock()
    
    tenant_id = uuid4()
    t1_id = uuid4()
    t2_id = uuid4()
    
    mock_txns = [
        MagicMock(id=t1_id, amount=100.0, date=datetime.now(), user_id="u1", vendor_id="v1", account_id="a1"),
        MagicMock(id=t2_id, amount=200.0, date=datetime.now() - timedelta(days=1), user_id="u1", vendor_id="v1", account_id="a1"),
    ]
    
    # Configure mock responses
    mock_txn_repo.get_by_tenant.return_value = mock_txns
    mock_txn_repo.get_unanalyzed_ids.return_value = [t1_id, t2_id]
    mock_feature_repo.bulk_upsert.return_value = 2
    
    pipeline = FeaturePipeline(mock_txn_repo, mock_feature_repo)
    
    # Act
    result = await pipeline.run(tenant_id)
    
    # Assert
    assert result["features_computed"] == 2
    assert mock_feature_repo.bulk_upsert.called
    args, _ = mock_feature_repo.bulk_upsert.call_args
    records = args[0]
    assert len(records) == 2
    
    # Verify records have expected keys
    expected_keys = [
        "transaction_id", "z_score", "rolling_avg_30d", "deviation_ratio",
        "user_avg_amount", "user_std_amount", "amount_vs_user_avg",
        "txn_count_last_24h", "txn_count_last_7d", "freq_ratio"
    ]
    for key in expected_keys:
        assert key in records[0]

@pytest.mark.asyncio
async def test_feature_pipeline_incremental_fetch():
    # Arrange
    mock_txn_repo = AsyncMock()
    mock_feature_repo = AsyncMock()
    
    tenant_id = uuid4()
    t1_id = uuid4()
    
    mock_txn = MagicMock(id=t1_id, amount=150.0, date=datetime.now(), user_id="u1", vendor_id="v1", account_id="a1")
    
    mock_txn_repo.get_unanalyzed_ids.return_value = [t1_id]
    mock_txn_repo.get_by_id.return_value = mock_txn
    mock_feature_repo.bulk_upsert.return_value = 1
    
    pipeline = FeaturePipeline(mock_txn_repo, mock_feature_repo)
    
    # Act
    result = await pipeline.run(tenant_id, recompute_all=False)
    
    # Assert
    assert result["features_computed"] == 1
    assert mock_txn_repo.get_by_id.called
    assert mock_txn_repo.get_by_id.call_args[0][0] == t1_id

@pytest.mark.asyncio
async def test_feature_pipeline_empty():
    mock_txn_repo = AsyncMock()
    mock_feature_repo = AsyncMock()
    
    mock_txn_repo.get_unanalyzed_ids.return_value = []
    
    pipeline = FeaturePipeline(mock_txn_repo, mock_feature_repo)
    result = await pipeline.run(uuid4(), recompute_all=False)
    
    assert result["features_computed"] == 0
