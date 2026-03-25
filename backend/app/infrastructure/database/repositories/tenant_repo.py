from typing import Optional, Dict, Any, List
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from app.core.interfaces.repo_interface import ITenantRepo
from app.domain.models.tenant import Tenant
from datetime import datetime

class PostgresTenantRepo(ITenantRepo):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_api_key_hash(self, api_key_hash: str) -> Optional[Tenant]:
        result = await self.session.execute(select(Tenant).where(Tenant.api_key == api_key_hash))
        return result.scalar_one_or_none()

    async def get_by_id(self, id: UUID) -> Optional[Tenant]:
        result = await self.session.execute(select(Tenant).where(Tenant.id == id))
        return result.scalar_one_or_none()

    async def list_all(self) -> List[Tenant]:
        result = await self.session.execute(select(Tenant).order_by(Tenant.name))
        return result.scalars().all()

    async def create(self, tenant_data: Dict[str, Any]) -> Tenant:
        tenant = Tenant(**tenant_data)
        self.session.add(tenant)
        await self.session.flush()
        return tenant

    async def update(self, id: UUID, tenant_data: Dict[str, Any]) -> Optional[Tenant]:
        tenant = await self.get_by_id(id)
        if not tenant:
            return None
        for key, value in tenant_data.items():
            if value is not None:
                setattr(tenant, key, value)
        await self.session.flush()
        return tenant

    async def update_last_active(self, id: UUID) -> None:
        await self.session.execute(
            update(Tenant).where(Tenant.id == id).values(last_active=datetime.utcnow())
        )
        await self.session.flush()
