import pytest
from uuid import uuid4
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from app.infrastructure.database.repositories.transaction_repo import PostgresTransactionRepo
from app.domain.models.transaction import Transaction

@pytest.mark.asyncio
async def test_count_since_mock():
    mock_session = AsyncMock()
    repo = PostgresTransactionRepo(mock_session)
    tenant_id = uuid4()
    since_date = datetime.utcnow() - timedelta(days=1)
    
    # Mock return value for the count query
    mock_result = MagicMock()
    mock_result.scalar.return_value = 42
    mock_session.execute.return_value = mock_result
    
    count = await repo.count_since(tenant_id, since_date)
    
    assert count == 42
    assert mock_session.execute.called
    
    # Check if the query contains the correct conditions
    args, _ = mock_session.execute.call_args
    query_str = str(args[0])
    assert "transactions.tenant_id =" in query_str
    assert "transactions.created_at >=" in query_str
