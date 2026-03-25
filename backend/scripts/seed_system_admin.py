import asyncio
import os
import sys
from uuid import UUID
from datetime import datetime

# Add parent directory to path to allow imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.infrastructure.database.session import AsyncSessionLocal
from app.domain.models.tenant import Tenant
from sqlalchemy import select

async def seed_system_admin_tenant():
    SYSTEM_ADMIN_ID = UUID("00000000-0000-0000-0000-000000000000")
    
    async with AsyncSessionLocal() as session:
        # Check if exists
        result = await session.execute(select(Tenant).where(Tenant.id == SYSTEM_ADMIN_ID))
        existing = result.scalar_one_or_none()
        
        if existing:
            print("System Admin tenant already exists.")
            return

        # Create it
        system_admin = Tenant(
            id=SYSTEM_ADMIN_ID,
            name="system-admin",
            display_name="System Administration",
            is_active=True,
            api_key="system_admin_reserved", # Reserved, not for regular login
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        
        session.add(system_admin)
        await session.commit()
        print(f"Successfully created System Admin tenant with ID: {SYSTEM_ADMIN_ID}")

if __name__ == "__main__":
    asyncio.run(seed_system_admin_tenant())
