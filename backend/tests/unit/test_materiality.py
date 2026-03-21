import pytest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from decimal import Decimal
from datetime import datetime

from app.agents.investigator_agent import InvestigatorAgent
from app.core.interfaces.agent_interface import AgentContext
from app.core.interfaces.tool_interface import ToolResult

@pytest.mark.asyncio
async def test_materiality_filter_suppression():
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
    
    # 1. Transaction below threshold ($100 < $500)
    mock_txn = MagicMock(id=txn_id, amount=Decimal("100.00"), date=datetime.now(), vendor_id="v1", user_id="u1")
    mock_txn_repo.get_by_id.return_value = mock_txn
    
    mock_features = MagicMock(transaction_id=txn_id, z_score=5.0, deviation_ratio=10.0, amount_vs_user_avg=5.0, 
                              txn_count_last_24h=1, freq_ratio=1.0, day_of_week=1, is_weekend=False, is_month_end=False, hour_of_day=10)
    mock_feature_repo.get_by_transaction_id.return_value = mock_features
    
    # 2. Tools return HIGH anomaly
    mock_rule_tool.name = "rule_engine"
    mock_rule_tool.run.return_value = ToolResult(score=0.9, is_anomaly=True, raw_output={"flags": ["Extremely high"]}, confidence=1.0)
    mock_stat_tool.name = "stat_engine"
    mock_stat_tool.run.return_value = ToolResult(score=0.9, is_anomaly=True, raw_output={}, confidence=1.0)
    mock_ml_tool.name = "ml_engine"
    mock_ml_tool.run.return_value = ToolResult(score=0.9, is_anomaly=True, raw_output={}, confidence=1.0)
    mock_ae_tool.name = "ae_engine"
    mock_ae_tool.run.return_value = ToolResult(score=0.9, is_anomaly=True, raw_output={}, confidence=1.0)
    
    # 3. Config with $500 materiality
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
    result = await agent.run(context)
    
    # Assert
    assert result.success is True
    assert result.output["risk_level"] == "Low"
    assert result.output["is_flagged"] is False
