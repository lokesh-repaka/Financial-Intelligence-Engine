
import asyncio
from sqlalchemy import text
from app.infrastructure.database.session import AsyncSessionLocal

async def update():
    async with AsyncSessionLocal() as session:
        await session.execute(text("UPDATE admins SET id='564faead-797a-4da3-8ec6-07690c4e476d'"))
        await session.commit()
        print('Admin ID updated successfully to 564faead-797a-4da3-8ec6-07690c4e476d')

if __name__ == "__main__":
    asyncio.run(update())
