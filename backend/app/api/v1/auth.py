from fastapi import APIRouter, Depends, Request
from datetime import datetime
from app.core.auth_service import AuthService
from app.api.dependencies import get_auth_service, require_any_auth
from app.domain.schemas.auth import (
    AdminLoginRequest, 
    TenantLoginRequest, 
    RefreshTokenRequest, 
    AccessTokenResponse, 
    MeResponse,
    TokenPair
)
from app.domain.schemas.common import APIResponse, ResponseMeta

router = APIRouter()

@router.post("/admin/login", response_model=APIResponse[TokenPair])
async def admin_login(
    body: AdminLoginRequest, 
    request: Request,
    auth_service: AuthService = Depends(get_auth_service)
):
    tokens = await auth_service.login_admin(body.username, body.password)
    return APIResponse(
        success=True,
        data=tokens,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )

@router.post("/tenant/login", response_model=APIResponse[TokenPair])
async def tenant_login(
    body: TenantLoginRequest, 
    request: Request,
    auth_service: AuthService = Depends(get_auth_service)
):
    tokens = await auth_service.login_tenant(body.api_key)
    return APIResponse(
        success=True,
        data=tokens,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )

@router.post("/refresh", response_model=APIResponse[AccessTokenResponse])
async def refresh_token(
    body: RefreshTokenRequest, 
    request: Request,
    auth_service: AuthService = Depends(get_auth_service)
):
    new_access = await auth_service.refresh_access_token(body.refresh_token)
    return APIResponse(
        success=True,
        data=AccessTokenResponse(access_token=new_access),
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )

@router.get("/me", response_model=APIResponse[MeResponse])
async def get_me(
    request: Request,
    current_user: dict = Depends(require_any_auth)
):
    data = MeResponse(
        role=current_user["role"],
        id=current_user["sub"],
        display_name=current_user.get("display_name"),
        username=current_user.get("username")
    )
    return APIResponse(
        success=True,
        data=data,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )
