import pytest
import os
import joblib
import numpy as np
from sklearn.ensemble import IsolationForest
from app.tools.ml_tools.isolation_forest import IsolationForestTool
from app.core.ml.constants import FEATURE_COLUMNS

@pytest.fixture
def mock_model_path(tmp_path):
    model_path = tmp_path / "test_isolation_forest.joblib"
    # Create and save a dummy model
    model = IsolationForest(n_estimators=10, random_state=42)
    # Fit on some dummy data
    X = np.random.rand(100, len(FEATURE_COLUMNS))
    model.fit(X)
    joblib.dump(model, str(model_path))
    return str(model_path)

@pytest.mark.asyncio
async def test_model_loads(mock_model_path):
    tool = IsolationForestTool(model_path=mock_model_path)
    assert tool.model is not None

@pytest.mark.asyncio
async def test_predict_normal(mock_model_path):
    tool = IsolationForestTool(model_path=mock_model_path)
    # Random normal-ish data
    input_data = {col: 0.5 for col in FEATURE_COLUMNS}
    result = await tool.run(input_data)
    assert result.score is not None
    assert isinstance(result.is_anomaly, bool)

@pytest.mark.asyncio
async def test_model_not_found_graceful():
    tool = IsolationForestTool(model_path="non_existent_path.joblib")
    input_data = {col: 0.5 for col in FEATURE_COLUMNS}
    result = await tool.run(input_data)
    assert result.score == 0.5
    assert result.is_anomaly is False
    assert result.raw_output["error"] == "model_not_trained"

@pytest.mark.asyncio
async def test_feature_order_consistent(mock_model_path):
    tool = IsolationForestTool(model_path=mock_model_path)
    # Check if all feature columns are used
    input_data = {col: 1.0 for col in FEATURE_COLUMNS}
    # This shouldn't raise any errors
    await tool.run(input_data)
