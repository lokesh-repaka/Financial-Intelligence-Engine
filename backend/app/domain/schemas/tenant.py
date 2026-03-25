from pydantic import BaseModel, ConfigDict
from uuid import UUID
from datetime import datetime
from typing import Optional, List

class TenantBase(BaseModel):
    name: str
    display_name: Optional[str] = None
    is_active: bool = True
    status: str = "active"

class TenantCreate(TenantBase):
    pass

class TenantUpdate(TenantBase):
    name: Optional[str] = None
    display_name: Optional[str] = None
    is_active: Optional[bool] = None
    status: Optional[str] = None

class TenantResponse(TenantBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    created_at: datetime
    updated_at: datetime
    last_active: Optional[datetime] = None

class TenantCreateResponse(TenantResponse):
    api_key: str # The raw API key shown only once
