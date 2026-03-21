from datetime import timedelta, datetime
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status, Request
from pydantic import BaseModel
from app.core.security import create_access_token
from app.api.dependencies import get_tenant_repo
from app.core.interfaces.repo_interface import ITenantRepo
from app.config import settings
from app.domain.schemas.common import APIResponse, ResponseMeta

router = APIRouter()

class TokenRequest(BaseModel):
    api_key: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    tenant_id: UUID

@router.post("/token", response_model=APIResponse[TokenResponse])
async def login_for_access_token(
    request: Request,
    token_request: TokenRequest,
    tenant_repo: ITenantRepo = Depends(get_tenant_repo)
):
    tenant = await tenant_repo.get_by_api_key(token_request.api_key)
    if not tenant or not tenant.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API Key",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        subject=tenant.id, expires_delta=access_token_expires
    )
    
    data = TokenResponse(
        access_token=access_token,
        token_type="bearer",
        tenant_id=tenant.id
    )
    
    return APIResponse(
        success=True,
        data=data,
        meta=ResponseMeta(
            timestamp=datetime.now(),
            request_id=request.state.request_id
        )
    )
