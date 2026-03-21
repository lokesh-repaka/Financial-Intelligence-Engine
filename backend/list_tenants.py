import asyncio
from sqlalchemy import select
from app.infrastructure.database.session import AsyncSessionLocal
from app.domain.models.tenant import Tenant

async def list_tenants():
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Tenant))
        tenants = result.scalars().all()
        if not tenants:
            print("No tenants found.")
            return
        for tenant in tenants:
            print(f"ID: {tenant.id}, Name: {tenant.name}, API Key: {tenant.api_key}, Active: {tenant.is_active}")

if __name__ == "__main__":
    asyncio.run(list_tenants())
