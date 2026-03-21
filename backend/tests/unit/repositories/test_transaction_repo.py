import pytest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4
from datetime import datetime
from decimal import Decimal
from app.infrastructure.database.repositories.transaction_repo import PostgresTransactionRepo
from app.domain.models.transaction import Transaction

@pytest.mark.asyncio
async def test_bulk_insert_calls_execute():
    # Arrange
    mock_session = AsyncMock()
    repo = PostgresTransactionRepo(mock_session)
    tenant_id = uuid4()
    records = [
        {
            "tenant_id": tenant_id,
            "transaction_id": "txn1",
            "amount": Decimal("100.00"),
            "date": datetime.now(),
            "user_id": "user1",
            "account_id": "acc1",
            "vendor_id": "vend1",
            "transaction_type": "purchase"
        }
    ]
    
    # Act
    await repo.bulk_insert(records)
    
    # Assert
    assert mock_session.execute.called
    # The actual call is a complex SQLAlchemy object, so we verify execute was called

@pytest.mark.asyncio
async def test_get_by_id_returns_record():
    # Arrange
    mock_session = AsyncMock()
    mock_result = MagicMock()
    txn_id = uuid4()
    mock_transaction = Transaction(id=txn_id)
    mock_result.scalar_one_or_none.return_value = mock_transaction
    mock_session.execute.return_value = mock_result
    
    repo = PostgresTransactionRepo(mock_session)
    
    # Act
    result = await repo.get_by_id(txn_id)
    
    # Assert
    assert result == mock_transaction
    assert mock_session.execute.called
