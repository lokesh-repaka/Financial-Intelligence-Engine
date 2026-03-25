import asyncio
import os
import sys
from uuid import uuid4
from datetime import datetime

# Add parent directory to path to allow imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.infrastructure.database.session import AsyncSessionLocal
from app.domain.models.admin import Admin
from app.core.security import get_password_hash
from sqlalchemy import select

async def seed_admin():
    print("Seeding initial admin user...")
    
    username = os.getenv("ADMIN_USERNAME", "admin")
    password = os.getenv("ADMIN_PASSWORD", "admin123")
    email = os.getenv("ADMIN_EMAIL", "admin@finintel.ai")
    
    async with AsyncSessionLocal() as session:
        # Check if admin already exists
        result = await session.execute(select(Admin).where(Admin.username == username))
        existing = result.scalar_one_or_none()
        
        if existing:
            print(f"Admin '{username}' already exists. Updating password...")
            existing.password_hash = get_password_hash(password)
            await session.commit()
            print(f"Successfully updated password for admin: {username}")
            return

        admin = Admin(
            id=uuid4(),
            username=username,
            email=email,
            password_hash=get_password_hash(password),
            is_active=True,
            created_at=datetime.utcnow()
        )
        
        session.add(admin)
        await session.commit()
        print(f"Successfully created admin user: {username}")
        print(f"IMPORTANT: Change the default password after first login.")

if __name__ == "__main__":
    asyncio.run(seed_admin())
