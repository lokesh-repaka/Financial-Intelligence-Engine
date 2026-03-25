
import asyncio
import os
import sys
from sqlalchemy import text

# Add parent directory to path to allow imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.infrastructure.database.session import AsyncSessionLocal

async def check_anomalies():
    async with AsyncSessionLocal() as session:
        result = await session.execute(text("SELECT hybrid_score, risk_level, tools_used FROM anomalies LIMIT 10"))
        rows = result.fetchall()
        if not rows:
            print("No anomalies found in table.")
            return
            
        print(f"Sample Anomalies (Top 10):")
        for row in rows:
            print(f"Score: {row.hybrid_score}, Risk: {row.risk_level}, Tools: {row.tools_used}")

if __name__ == "__main__":
    asyncio.run(check_anomalies())
