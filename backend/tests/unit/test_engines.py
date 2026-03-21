import pytest
from app.tools.data_tools.rule_engine import RuleEngineTool
from app.tools.data_tools.stat_engine import StatisticalEngineTool
from app.config import settings

@pytest.mark.asyncio
async def test_rule_large_txn_above_threshold():
    tool = RuleEngineTool()
    input_data = {"amount": settings.LARGE_TXN_THRESHOLD + 1}
    result = await tool.run(input_data)
    assert result.score >= 0.4
    assert any("Large transaction" in flag for flag in result.raw_output["flags"])

@pytest.mark.asyncio
async def test_rule_weekend_flag():
    tool = RuleEngineTool()
    input_data = {"is_weekend": True}
    result = await tool.run(input_data)
    assert result.score >= 0.15
    assert "Transaction on weekend" in result.raw_output["flags"]

@pytest.mark.asyncio
async def test_rule_high_frequency():
    tool = RuleEngineTool()
    input_data = {"txn_count_last_24h": settings.HIGH_FREQ_24H + 1}
    result = await tool.run(input_data)
    assert result.score >= 0.35
    assert any("User made" in flag for flag in result.raw_output["flags"])

@pytest.mark.asyncio
async def test_stat_high_zscore():
    tool = StatisticalEngineTool()
    input_data = {"z_score": 4.0, "deviation_ratio": 1.0}
    result = await tool.run(input_data)
    assert result.score > 0.35
    assert result.is_anomaly is True
    assert result.raw_output["zscore_contrib"] == 0.6

@pytest.mark.asyncio
async def test_stat_no_history():
    tool = StatisticalEngineTool()
    input_data = {"z_score": None, "deviation_ratio": None}
    result = await tool.run(input_data)
    assert result.score == 0.0
    assert result.is_anomaly is False

@pytest.mark.asyncio
async def test_stat_normal_amount():
    tool = StatisticalEngineTool()
    input_data = {"z_score": 0.5, "deviation_ratio": 1.1}
    result = await tool.run(input_data)
    assert result.is_anomaly is False
    assert result.score < settings.STAT_ANOMALY_THRESHOLD
