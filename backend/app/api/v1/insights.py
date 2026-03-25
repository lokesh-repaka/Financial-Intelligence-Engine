from fastapi import APIRouter, Depends, Request
from uuid import UUID
from app.api.dependencies import (
    get_dashboard_service, 
    get_active_tenant_id, 
    require_any_auth
)
from app.services.dashboard_service import DashboardService
from app.domain.schemas.insights import InsightsMetrics, SignalContribution, ModelAgreementStats
from app.domain.schemas.common import APIResponse, ResponseMeta
from datetime import datetime

router = APIRouter(dependencies=[Depends(require_any_auth)])

@router.get("/metrics", response_model=APIResponse[InsightsMetrics])
async def get_metrics(
    request: Request,
    service: DashboardService = Depends(get_dashboard_service),
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    data = await service.get_insights_metrics(tenant_id)
    return APIResponse(
        success=True,
        data=data,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )

@router.get("/signal-contribution", response_model=APIResponse[SignalContribution])
async def get_signal_contribution(
    request: Request,
    service: DashboardService = Depends(get_dashboard_service),
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    data = await service.get_signal_contribution(tenant_id)
    return APIResponse(
        success=True,
        data=data,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )

@router.get("/model-agreement", response_model=APIResponse[ModelAgreementStats])
async def get_model_agreement(
    request: Request,
    service: DashboardService = Depends(get_dashboard_service),
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    data = await service.get_model_agreement(tenant_id)
    return APIResponse(
        success=True,
        data=data,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )
