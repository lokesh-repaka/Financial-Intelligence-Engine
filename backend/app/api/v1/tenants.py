from fastapi import APIRouter, Depends, HTTPException, status, Request
from typing import List, Dict, Any
from uuid import UUID, uuid4
import secrets
import hashlib
from app.core.interfaces.repo_interface import ITenantRepo
from app.api.dependencies import get_tenant_repo, require_admin
from app.domain.schemas.tenant import TenantResponse, TenantCreate, TenantUpdate, TenantCreateResponse
from app.domain.schemas.common import APIResponse, ResponseMeta
from datetime import datetime

router = APIRouter(dependencies=[Depends(require_admin)])

@router.get("/", response_model=APIResponse[List[TenantResponse]])
async def list_tenants(
    request: Request,
    repo: ITenantRepo = Depends(get_tenant_repo)
):
    """
    Lists all tenants in the system.
    """
    tenants = await repo.list_all()
    return APIResponse(
        success=True,
        data=tenants,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )

@router.post("/", response_model=APIResponse[TenantCreateResponse], status_code=status.HTTP_201_CREATED)
async def create_tenant(
    request: Request,
    tenant_in: TenantCreate,
    current_admin: dict = Depends(require_admin),
    repo: ITenantRepo = Depends(get_tenant_repo)
):
    """
    Creates a new tenant and generates a secure API key.
    """
    # Generate a secure API key
    raw_api_key = f"sk_{secrets.token_urlsafe(32)}"
    # Hash for storage
    api_key_hash = hashlib.sha256(raw_api_key.encode()).hexdigest()
    
    tenant_data = {
        "id": uuid4(),
        "name": tenant_in.name,
        "display_name": tenant_in.display_name or tenant_in.name,
        "is_active": tenant_in.is_active,
        "status": tenant_in.status,
        "api_key": api_key_hash,
        "created_by": UUID(current_admin["sub"]),
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }
    
    tenant = await repo.create(tenant_data)
    
    # Return response with raw_api_key (shown only once)
    resp_data = TenantCreateResponse.model_validate(tenant)
    resp_data.api_key = raw_api_key
    
    return APIResponse(
        success=True,
        data=resp_data,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )

@router.patch("/{id}", response_model=APIResponse[TenantResponse])
async def update_tenant(
    request: Request,
    id: UUID,
    tenant_in: TenantUpdate,
    repo: ITenantRepo = Depends(get_tenant_repo)
):
    """
    Updates tenant details.
    """
    tenant = await repo.update(id, tenant_in.model_dump(exclude_unset=True))
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    return APIResponse(
        success=True,
        data=tenant,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )

@router.post("/{id}/rotate-key", response_model=APIResponse[TenantCreateResponse])
async def rotate_api_key(
    request: Request,
    id: UUID,
    repo: ITenantRepo = Depends(get_tenant_repo)
):
    """
    Generates a new API key for the tenant.
    """
    raw_new_key = f"sk_{secrets.token_urlsafe(32)}"
    api_key_hash = hashlib.sha256(raw_new_key.encode()).hexdigest()
    
    tenant = await repo.update(id, {"api_key": api_key_hash, "updated_at": datetime.utcnow()})
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    resp_data = TenantCreateResponse.model_validate(tenant)
    resp_data.api_key = raw_new_key

    return APIResponse(
        success=True,
        data=resp_data,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )
