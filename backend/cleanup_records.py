import asyncio
import sys
import os

# Ensure backend directory is in sys.path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.append(current_dir)

from sqlalchemy import delete, func, select
from app.infrastructure.database.session import AsyncSessionLocal
from app.domain.models.anomaly import Anomaly
from app.domain.models.feature import Feature
from app.domain.models.agent_log import AgentLog
from app.domain.models.transaction import Transaction

async def cleanup():
    async with AsyncSessionLocal() as session:
        async with session.begin():
            # Define tables in order
            tables = [
                ("anomalies", Anomaly),
                ("features", Feature),
                ("agent_logs", AgentLog),
                ("transactions", Transaction)
            ]
            
            results = {}
            
            for name, model in tables:
                # Count current records
                count_stmt = select(func.count()).select_from(model)
                count_res = await session.execute(count_stmt)
                count = count_res.scalar()
                
                # Delete records
                delete_stmt = delete(model)
                await session.execute(delete_stmt)
                
                results[name] = count
            
            print("Cleanup Summary:")
            for name, count in results.items():
                print(f"Table '{name}': Deleted {count} records.")

if __name__ == "__main__":
    asyncio.run(cleanup())
