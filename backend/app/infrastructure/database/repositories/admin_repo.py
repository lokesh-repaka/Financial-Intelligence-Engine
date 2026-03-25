from typing import Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from app.core.interfaces.repo_interface import IAdminRepo
from app.domain.models.admin import Admin
from datetime import datetime

class PostgresAdminRepo(IAdminRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_username(self, username: str) -> Optional[Admin]:
        result = await self.session.execute(select(Admin).where(Admin.username == username))
        return result.scalar_one_or_none()

    async def get_by_id(self, id: UUID) -> Optional[Admin]:
        result = await self.session.execute(select(Admin).where(Admin.id == id))
        return result.scalar_one_or_none()

    async def update_last_login(self, id: UUID) -> None:
        await self.session.execute(
            update(Admin).where(Admin.id == id).values(last_login=datetime.utcnow())
        )
        await self.session.flush()
