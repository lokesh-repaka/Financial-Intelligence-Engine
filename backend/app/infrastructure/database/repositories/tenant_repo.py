from typing import Optional, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.interfaces.repo_interface import ITenantRepo
from app.domain.models.tenant import Tenant

class PostgresTenantRepo(ITenantRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_api_key(self, api_key: str) -> Optional[Tenant]:
        result = await self.session.execute(select(Tenant).where(Tenant.api_key == api_key))
        return result.scalar_one_or_none()

    async def get_by_id(self, id: UUID) -> Optional[Tenant]:
        result = await self.session.execute(select(Tenant).where(Tenant.id == id))
        return result.scalar_one_or_none()

    async def create(self, tenant_data: Dict[str, Any]) -> Tenant:
        tenant = Tenant(**tenant_data)
        self.session.add(tenant)
        await self.session.flush()
        return tenant
