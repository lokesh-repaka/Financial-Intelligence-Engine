import pytest
import torch
import numpy as np
import joblib
import os
from sklearn.preprocessing import StandardScaler
from app.tools.ml_tools.autoencoder import AutoencoderTool
from app.core.ml.autoencoder_model import AutoencoderModel
from app.core.ml.constants import FEATURE_COLUMNS

@pytest.fixture
def mock_ae_assets(tmp_path):
    model_path = tmp_path / "autoencoder.pt"
    scaler_path = tmp_path / "scaler.joblib"
    threshold_path = tmp_path / "threshold.joblib"
    
    # 1. Create dummy model
    model = AutoencoderModel(input_dim=len(FEATURE_COLUMNS))
    torch.save(model.state_dict(), str(model_path))
    
    # 2. Create dummy scaler
    scaler = StandardScaler()
    X = np.random.rand(10, len(FEATURE_COLUMNS))
    scaler.fit(X)
    joblib.dump(scaler, str(scaler_path))
    
    # 3. Create dummy threshold
    joblib.dump({"reconstruction_threshold": 0.05}, str(threshold_path))
    
    return str(model_path), str(scaler_path), str(threshold_path)

@pytest.mark.asyncio
async def test_autoencoder_tool_loads(mock_ae_assets):
    m, s, t = mock_ae_assets
    tool = AutoencoderTool(model_path=m, scaler_path=s, threshold_path=t)
    assert tool.model is not None
    assert tool.scaler is not None
    assert tool.threshold == 0.05

@pytest.mark.asyncio
async def test_autoencoder_tool_run(mock_ae_assets):
    m, s, t = mock_ae_assets
    tool = AutoencoderTool(model_path=m, scaler_path=s, threshold_path=t)
    
    input_data = {col: 0.5 for col in FEATURE_COLUMNS}
    result = await tool.run(input_data)
    
    assert result.score >= 0.0
    assert result.score <= 1.0
    assert "mse" in result.raw_output
    assert isinstance(result.is_anomaly, bool)

@pytest.mark.asyncio
async def test_autoencoder_tool_missing_assets():
    tool = AutoencoderTool(model_path="no.pt", scaler_path="no.joblib", threshold_path="no.joblib")
    input_data = {col: 0.5 for col in FEATURE_COLUMNS}
    result = await tool.run(input_data)
    
    assert result.confidence == 0.0
    assert result.raw_output["error"] == "model_not_ready"
