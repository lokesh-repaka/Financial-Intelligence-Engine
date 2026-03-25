
import asyncio
from sqlalchemy import text
from uuid import UUID
from app.infrastructure.database.session import AsyncSessionLocal

async def check():
    tid = UUID('fd359e59-b3bd-4ab4-a94a-fc22f2a6c748')
    async with AsyncSessionLocal() as session:
        r1 = await session.execute(text("SELECT count(*) FROM transactions WHERE tenant_id = :tid"), {'tid': tid})
        txns = r1.scalar()
        
        r2 = await session.execute(text("SELECT count(*) FROM features f JOIN transactions t ON f.transaction_id = t.id WHERE t.tenant_id = :tid"), {'tid': tid})
        feats = r2.scalar()
        
        print(f"Tenant: {tid}")
        print(f"Transactions: {txns}")
        print(f"Features: {feats}")

if __name__ == "__main__":
    asyncio.run(check())
