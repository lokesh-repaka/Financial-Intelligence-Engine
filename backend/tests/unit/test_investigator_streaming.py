import pytest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from decimal import Decimal
from datetime import datetime

from app.agents.investigator_agent import InvestigatorAgent
from app.core.interfaces.agent_interface import AgentContext
from app.core.interfaces.tool_interface import ToolResult

@pytest.mark.asyncio
async def test_investigator_agent_stream_run_steps():
    # Arrange
    mock_llm = AsyncMock()
    mock_rule_tool = AsyncMock()
    mock_stat_tool = AsyncMock()
    mock_ml_tool = AsyncMock()
    mock_ae_tool = AsyncMock()
    mock_txn_repo = AsyncMock()
    mock_feature_repo = AsyncMock()
    mock_anomaly_repo = AsyncMock()
    mock_agent_log_repo = AsyncMock()
    mock_config_repo = AsyncMock()
    
    txn_id = uuid4()
    tenant_id = uuid4()
    
    mock_txn = MagicMock(id=txn_id, amount=Decimal("1000.00"), date=datetime.now(), vendor_id="v1", user_id="u1")
    mock_txn_repo.get_by_id.return_value = mock_txn
    
    mock_features = MagicMock(transaction_id=txn_id, z_score=2.5, deviation_ratio=3.0, amount_vs_user_avg=1.5, 
                              txn_count_last_24h=5, freq_ratio=2.0, day_of_week=1, is_weekend=False, is_month_end=False, hour_of_day=10)
    mock_feature_repo.get_by_transaction_id.return_value = mock_features
    
    mock_rule_tool.name = "rule_engine"
    mock_rule_tool.run.return_value = ToolResult(score=0.5, is_anomaly=True, raw_output={"flags": ["Test rule"]}, confidence=1.0)
    mock_stat_tool.name = "statistical_engine"
    mock_stat_tool.run.return_value = ToolResult(score=0.6, is_anomaly=True, raw_output={"z_score": 2.5}, confidence=0.85)
    mock_ml_tool.name = "isolation_forest"
    mock_ml_tool.run.return_value = ToolResult(score=0.4, is_anomaly=False, raw_output={"prediction": 1}, confidence=0.9)
    mock_ae_tool.name = "autoencoder"
    mock_ae_tool.run.return_value = ToolResult(score=0.3, is_anomaly=False, raw_output={"mse": 0.01}, confidence=0.8)
    
    mock_llm.complete.return_value = "Test narrative"
    
    mock_config_repo.get_by_tenant.return_value = {
        "materiality_threshold": 500.0,
        "rule_weight": 0.4, "stat_weight": 0.2, "if_weight": 0.2, "ae_weight": 0.2,
        "high_score_min": 70, "medium_score_min": 40
    }
    
    agent = InvestigatorAgent(
        mock_llm, mock_rule_tool, mock_stat_tool, mock_ml_tool, mock_ae_tool,
        mock_txn_repo, mock_feature_repo, mock_anomaly_repo, mock_agent_log_repo, mock_config_repo
    )
    
    context = AgentContext(transaction_id=txn_id, tenant_id=tenant_id)
    
    # Act
    steps = []
    async for step in agent.stream_run(context):
        steps.append(step)
    
    # Assert
    assert len(steps) > 5
    assert steps[-1]["type"] == "complete"
    step_contents = [s.get("content", "") for s in steps]
    assert any("Executing rule_engine" in c for c in step_contents)
    assert any("Executing autoencoder" in c for c in step_contents)
