import asyncio
import os
import sys
from uuid import UUID

# Add parent directory to path to allow imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.infrastructure.database.session import AsyncSessionLocal
from app.domain.models.transaction import Transaction
from app.domain.models.anomaly import Anomaly
from sqlalchemy import select, func

async def check_data():
    SYSTEM_ADMIN_ID = UUID("00000000-0000-0000-0000-000000000000")
    
    async with AsyncSessionLocal() as session:
        # Transactions
        txn_count = await session.execute(select(func.count(Transaction.id)).where(Transaction.tenant_id == SYSTEM_ADMIN_ID))
        txns = txn_count.scalar()
        
        # Anomalies
        anom_count = await session.execute(
            select(func.count(Anomaly.id))
            .join(Transaction, Anomaly.transaction_id == Transaction.id)
            .where(Transaction.tenant_id == SYSTEM_ADMIN_ID)
        )
        anoms = anom_count.scalar()
        
        # Unanalyzed
        unanalyzed_query = (
            select(func.count(Transaction.id))
            .outerjoin(Anomaly, Transaction.id == Anomaly.transaction_id)
            .where(Transaction.tenant_id == SYSTEM_ADMIN_ID)
            .where(Anomaly.id == None)
        )
        unanalyzed_res = await session.execute(unanalyzed_query)
        unanalyzed = unanalyzed_res.scalar()

        print(f"System Admin Tenant ({SYSTEM_ADMIN_ID}):")
        print(f"  Total Transactions: {txns}")
        print(f"  Total Anomalies:    {anoms}")
        print(f"  Unanalyzed:         {unanalyzed}")

if __name__ == "__main__":
    asyncio.run(check_data())
