
import asyncio
from sqlalchemy import text
from app.infrastructure.database.session import AsyncSessionLocal

async def check():
    async with AsyncSessionLocal() as session:
        result = await session.execute(text("""
            SELECT hybrid_score, risk_level, rule_score, stat_score, ml_score, confidence, tools_used 
            FROM anomalies 
            ORDER BY hybrid_score DESC 
            LIMIT 20
        """))
        rows = result.fetchall()
        print(f"Count: {len(rows)}")
        for r in rows:
            print(f"Score: {r[0]}, Risk: {r[1]}, Rule: {r[2]}, Stat: {r[3]}, ML: {r[4]}, Conf: {r[5]}, Tools: {r[6]}")

if __name__ == "__main__":
    asyncio.run(check())
