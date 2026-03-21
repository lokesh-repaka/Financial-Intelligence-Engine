import pytest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from decimal import Decimal
from datetime import datetime

from app.agents.investigator_agent import InvestigatorAgent
from app.core.interfaces.agent_interface import AgentContext
from app.core.interfaces.tool_interface import ToolResult

@pytest.mark.asyncio
async def test_investigator_agent_run_success():
    # Arrange
    mock_llm = AsyncMock()
    mock_rule_tool = AsyncMock()
    mock_stat_tool = AsyncMock()
    mock_ml_tool = AsyncMock()
    mock_ae_tool = AsyncMock()
    mock_lstm_tool = AsyncMock()
    mock_txn_repo = AsyncMock()
    mock_feature_repo = AsyncMock()
    mock_anomaly_repo = AsyncMock()
    mock_agent_log_repo = AsyncMock()
    mock_config_repo = AsyncMock()
    
    txn_id = uuid4()
    tenant_id = uuid4()
    
    # Mock transaction
    mock_txn = MagicMock(id=txn_id, amount=Decimal("1000.00"), date=datetime.now(), vendor_id="v1", user_id="u1")
    mock_txn_repo.get_by_id.return_value = mock_txn
    
    # Mock features
    mock_features = MagicMock(transaction_id=txn_id, z_score=2.5, deviation_ratio=3.0, amount_vs_user_avg=1.5, 
                              txn_count_last_24h=5, freq_ratio=2.0, day_of_week=1, is_weekend=False, is_month_end=False, hour_of_day=10)
    mock_feature_repo.get_by_transaction_id.return_value = mock_features
    
    # Mock tool results
    mock_rule_tool.name = "rule_engine"
    mock_rule_tool.run.return_value = ToolResult(score=0.5, is_anomaly=True, raw_output={"flags": ["Test rule"]}, confidence=1.0)
    
    mock_stat_tool.name = "statistical_engine"
    mock_stat_tool.run.return_value = ToolResult(score=0.6, is_anomaly=True, raw_output={"z_score": 2.5}, confidence=0.85)
    
    mock_ml_tool.name = "isolation_forest"
    mock_ml_tool.run.return_value = ToolResult(score=0.4, is_anomaly=False, raw_output={"prediction": 1}, confidence=0.9)

    mock_ae_tool.name = "autoencoder"
    mock_ae_tool.run.return_value = ToolResult(score=0.3, is_anomaly=False, raw_output={"mse": 0.01}, confidence=0.8)

    mock_lstm_tool.name = "lstm_forecaster"
    mock_lstm_tool.run.return_value = ToolResult(score=0.2, is_anomaly=False, raw_output={"abs_error": 50}, confidence=0.75)
    
    # Mock LLM narrative
    mock_llm.complete.return_value = "This is a test narrative."

    mock_config_repo.get_by_tenant.return_value = {
        "materiality_threshold": 500.0,
        "rule_weight": 0.3, "stat_weight": 0.15, "if_weight": 0.15, "ae_weight": 0.2, "lstm_weight": 0.2,
        "high_score_min": 70, "medium_score_min": 40
    }
    
    agent = InvestigatorAgent(
        mock_llm, mock_rule_tool, mock_stat_tool, mock_ml_tool, mock_ae_tool, mock_lstm_tool,
        mock_txn_repo, mock_feature_repo, mock_anomaly_repo, mock_agent_log_repo, mock_config_repo
    )
    
    context = AgentContext(transaction_id=txn_id, tenant_id=tenant_id)
    
    # Act
    result = await agent.run(context)
    
    # Assert
    assert result.success is True
    assert result.output["hybrid_score"] > 0
    assert result.output["risk_level"] in ["Low", "Medium", "High"]
    
    assert mock_anomaly_repo.upsert.called
    assert mock_agent_log_repo.append_log.called
    assert mock_llm.complete.called

@pytest.mark.asyncio
async def test_investigator_agent_hybrid_score_calculation():
    agent = InvestigatorAgent(None, None, None, None, None, None, None, None, None, None, None)
    
    tool_results = {
        "rule_engine": MagicMock(score=0.5),
        "statistical_engine": MagicMock(score=0.6),
        "isolation_forest": MagicMock(score=0.4, confidence=0.9),
        "autoencoder": MagicMock(score=0.3, confidence=0.8),
        "lstm_forecaster": MagicMock(score=0.2, confidence=0.75)
    }

    config = {"high_score_min": 70, "medium_score_min": 40, "rule_weight": 0.3, "stat_weight": 0.15, "if_weight": 0.15, "ae_weight": 0.2, "lstm_weight": 0.2}
    
    # Applying power scaling (score^1.5) as done in InvestigatorAgent:
    # 0.5^1.5 = 0.3535
    # 0.6^1.5 = 0.4647
    # 0.4^1.5 = 0.2529
    # 0.3^1.5 = 0.1643
    # 0.2^1.5 = 0.0894
    # Weighted sum: 0.3*0.3535 + 0.15*0.4647 + 0.15*0.2529 + 0.2*0.1643 + 0.2*0.0894
    # = 0.10605 + 0.069705 + 0.037935 + 0.03286 + 0.01788 = 0.26443
    # Raw hybrid = 26.443
    # Scaling (hybrid < 30): 26.443 * 0.8 = 21.15
    score, risk = agent._compute_hybrid_score(tool_results, config)
    assert 21.1 <= score <= 21.2
    assert risk == "Low" # 21.15 is < 40
