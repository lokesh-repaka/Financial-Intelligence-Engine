import pytest
import torch
import numpy as np
import joblib
from sklearn.preprocessing import StandardScaler
from unittest.mock import AsyncMock, MagicMock
from app.tools.ml_tools.lstm_forecaster import LSTMForecasterTool
from app.core.ml.lstm_model import LSTMForecasterModel

@pytest.fixture
def mock_lstm_assets(tmp_path):
    model_path = tmp_path / "lstm.pt"
    scaler_path = tmp_path / "scaler.joblib"
    threshold_path = tmp_path / "threshold.joblib"
    
    # 1. Create dummy model
    model = LSTMForecasterModel(input_dim=3)
    torch.save(model.state_dict(), str(model_path))
    
    # 2. Create dummy scaler
    scaler = StandardScaler()
    X = np.random.rand(10, 3)
    scaler.fit(X)
    joblib.dump(scaler, str(scaler_path))
    
    # 3. Create dummy threshold
    joblib.dump({"mae_threshold": 50.0}, str(threshold_path))
    
    return str(model_path), str(scaler_path), str(threshold_path)

@pytest.mark.asyncio
async def test_lstm_tool_run_success(mock_lstm_assets):
    m, s, t = mock_lstm_assets
    mock_txn_repo = MagicMock()
    mock_txn_repo.session = MagicMock()
    mock_feature_repo = MagicMock()
    
    tool = LSTMForecasterTool(m, s, t, mock_txn_repo, mock_feature_repo)
    
    # Mock history fetching
    history = []
    for i in range(30):
        history.append({"amount": 100.0, "day_of_week": 1, "txn_count_last_24h": 5})
    
    # Mock the internal fetch method
    tool._fetch_user_history = AsyncMock(return_value=history)
    
    input_data = {
        "user_id": "u1",
        "amount": 500.0,
        "tenant_id": uuid4()
    }
    
    # Act
    result = await tool.run(input_data)
    
    # Assert
    assert result.score is not None
    assert "predicted_amount" in result.raw_output
    assert result.confidence == 0.75

from uuid import uuid4
