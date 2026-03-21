import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from app.agents.sql_copilot_agent import SQLCopilotAgent
from app.core.interfaces.agent_interface import AgentContext
from app.core.exceptions import ValidationError

@pytest.mark.asyncio
async def test_sql_copilot_generate_sql():
    mock_llm = AsyncMock()
    tenant_id = uuid4()
    mock_llm.complete.return_value = f"SELECT * FROM transactions WHERE tenant_id = '{tenant_id}' LIMIT 50"
    
    agent = SQLCopilotAgent(mock_llm)
    
    # Act
    sql = await agent._generate_sql("Show me all transactions", [], tenant_id)
    
    # Assert
    assert "SELECT" in sql
    assert str(tenant_id) in sql
    assert "LIMIT 50" in sql

def test_sql_copilot_validate_sql_success():
    agent = SQLCopilotAgent(AsyncMock())
    tenant_id = uuid4()
    sql = f"SELECT amount FROM transactions WHERE tenant_id = '{tenant_id}'"
    
    # Should not raise
    agent._validate_sql(sql, tenant_id)

def test_sql_copilot_validate_sql_forbidden():
    agent = SQLCopilotAgent(AsyncMock())
    tenant_id = uuid4()
    sql = f"DELETE FROM transactions WHERE tenant_id = '{tenant_id}'"
    
    with pytest.raises(ValidationError) as exc:
        agent._validate_sql(sql, tenant_id)
    assert "Forbidden SQL keyword" in str(exc.value)

def test_sql_copilot_validate_sql_missing_tenant():
    agent = SQLCopilotAgent(AsyncMock())
    tenant_id = uuid4()
    sql = "SELECT * FROM transactions" # Missing tenant filter
    
    with pytest.raises(ValidationError) as exc:
        agent._validate_sql(sql, tenant_id)
    assert "missing tenant isolation filter" in str(exc.value)

@pytest.mark.asyncio
async def test_sql_copilot_run_full_flow():
    mock_llm = AsyncMock()
    tenant_id = uuid4()
    
    # Mock SQL generation
    mock_llm.complete.side_effect = [
        f"SELECT amount FROM transactions WHERE tenant_id = '{tenant_id}' LIMIT 50", # First call: SQL
        "Here are your transactions." # Second call: Summary
    ]
    
    agent = SQLCopilotAgent(mock_llm)
    
    # Mock DB execution
    with patch('app.agents.sql_copilot_agent.AsyncSessionLocal') as mock_session_cls:
        mock_db = AsyncMock()
        mock_session_cls.return_value.__aenter__.return_value = mock_db
        
        mock_result = MagicMock()
        mock_result.all.return_value = [MagicMock(_asdict=lambda: {"amount": 100})]
        mock_db.execute.return_value = mock_result
        
        context = AgentContext(
            tenant_id=tenant_id,
            raw_data={"question": "Show transactions"}
        )
        
        # Act
        result = await agent.run(context)
        
        # Assert
        assert result.success is True
        assert result.output["answer"] == "Here are your transactions."
        assert "SELECT" in result.output["sql"]
        assert len(result.output["results"]) == 1
