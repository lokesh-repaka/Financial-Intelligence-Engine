from fastapi import APIRouter, Depends, Query, Request
from uuid import UUID
from datetime import date, datetime
from typing import Optional, List
from app.api.dependencies import (
    get_dashboard_service, 
    require_any_auth
)
from app.services.dashboard_service import DashboardService
from app.domain.schemas.dashboard import DashboardOverview, TopRiskyItem, RiskDistribution
from app.domain.schemas.common import APIResponse, ResponseMeta

router = APIRouter(dependencies=[Depends(require_any_auth)])

async def get_target_tenant_id(
    request: Request,
    payload: dict = Depends(require_any_auth),
    tenant_id: Optional[UUID] = Query(None)
) -> UUID:
    if payload["role"] == "admin":
        if tenant_id:
            return tenant_id
        # For admin without tenant_id, we might need a default or error
        # For now, let's allow it to be optional or use a placeholder
        return tenant_id or UUID("00000000-0000-0000-0000-000000000000")
    return UUID(payload["sub"])

@router.get("/overview", response_model=APIResponse[DashboardOverview])
async def get_overview(
    request: Request,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    service: DashboardService = Depends(get_dashboard_service),
    tenant_id: UUID = Depends(get_target_tenant_id)
):
    data = await service.get_overview(tenant_id, date_from, date_to)
    return APIResponse(
        success=True,
        data=data,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )

@router.get("/top-risky", response_model=APIResponse[List[TopRiskyItem]])
async def get_top_risky(
    request: Request,
    by: str = Query("user_id", enum=["user_id", "vendor_id"]),
    limit: int = 10,
    service: DashboardService = Depends(get_dashboard_service),
    tenant_id: UUID = Depends(get_target_tenant_id)
):
    data = await service.get_top_risky(tenant_id, by, limit)
    return APIResponse(
        success=True,
        data=data,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )

@router.get("/risk-distribution", response_model=APIResponse[RiskDistribution])
async def get_risk_distribution(
    request: Request,
    service: DashboardService = Depends(get_dashboard_service),
    tenant_id: UUID = Depends(get_target_tenant_id)
):
    data = await service.get_risk_distribution(tenant_id)
    return APIResponse(
        success=True,
        data=data,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )
