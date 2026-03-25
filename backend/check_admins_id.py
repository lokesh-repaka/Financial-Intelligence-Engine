
import asyncio
from sqlalchemy import text
from app.infrastructure.database.session import AsyncSessionLocal

async def check():
    async with AsyncSessionLocal() as session:
        result = await session.execute(text("SELECT id, username FROM admins"))
        admins = result.fetchall()
        print(f"Admins in DB: {admins}")

if __name__ == "__main__":
    asyncio.run(check())
