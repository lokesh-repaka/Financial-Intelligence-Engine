import asyncio
from app.infrastructure.database.session import AsyncSessionLocal
from sqlalchemy import text

async def get_ids():
    async with AsyncSessionLocal() as db:
        res = await db.execute(text('SELECT id, tenant_id FROM transactions LIMIT 1'))
        row = res.first()
        if row:
            print(f"{row[0]} {row[1]}")
        else:
            print("None")

if __name__ == "__main__":
    asyncio.run(get_ids())
