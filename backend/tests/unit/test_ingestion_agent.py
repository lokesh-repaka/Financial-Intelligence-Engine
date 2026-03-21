import pytest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from decimal import Decimal
import pandas as pd
import io

from app.agents.ingestion_agent import IngestionAgent
from app.core.interfaces.agent_interface import AgentContext
from app.domain.schemas.upload import MappingResult

@pytest.mark.asyncio
async def test_ingestion_agent_run_success():
    # Arrange
    mock_llm = AsyncMock()
    mock_repo = AsyncMock()
    
    mapping = {
        "Txn ID": "transaction_id",
        "Amount": "amount",
        "Date": "date"
    }
    
    mock_llm.complete_structured.return_value = MappingResult(
        mapping=mapping,
        confidence=0.9,
        reasoning="Matches column names to standard fields"
    )
    
    mock_repo.bulk_insert.return_value = 1
    
    agent = IngestionAgent(mock_llm, mock_repo)
    
    csv_data = "Txn ID,Amount,Date\n1,100.0,2023-01-01"
    df_sample = pd.read_csv(io.StringIO(csv_data))
    
    context = AgentContext(
        tenant_id=uuid4(),
        raw_data={
            "df_columns": df_sample.columns.tolist(),
            "sample_rows": df_sample.to_dict(orient='records'),
            "csv_content": csv_data.encode()
        }
    )
    
    # Act
    result = await agent.run(context)
    
    # Assert
    assert result.success is True
    assert result.output["row_count"] == 1
    assert result.output["column_mapping"] == mapping
    assert mock_repo.bulk_insert.called
    
    # Verify records passed to bulk_insert
    args, _ = mock_repo.bulk_insert.call_args
    records = args[0]
    assert len(records) == 1
    assert records[0]["transaction_id"] == "1"
    assert records[0]["amount"] == Decimal("100.0")
