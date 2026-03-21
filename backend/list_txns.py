import asyncio
from sqlalchemy import select
from app.infrastructure.database.session import AsyncSessionLocal
from app.domain.models.transaction import Transaction
from uuid import UUID

async def list_some_txns(tenant_id_str: str):
    async with AsyncSessionLocal() as session:
        tenant_id = UUID(tenant_id_str)
        result = await session.execute(select(Transaction).where(Transaction.tenant_id == tenant_id).limit(5))
        txns = result.scalars().all()
        for txn in txns:
            print(f"ID: {txn.id}, Ext ID: {txn.transaction_id}, Amount: {txn.amount}")

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        asyncio.run(list_some_txns(sys.argv[1]))
    else:
        print("Please provide tenant_id")
