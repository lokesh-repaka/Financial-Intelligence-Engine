from fastapi import APIRouter, Depends, Request
from uuid import UUID
from app.api.dependencies import (
    get_tenant_config_repo, 
    get_active_tenant_id, 
    require_admin
)
from app.core.interfaces.repo_interface import ITenantConfigRepo
from app.domain.schemas.config import TenantConfigResponse, TenantConfigUpdate, RiskWeights, RiskLevels
from app.domain.schemas.common import APIResponse, ResponseMeta
from datetime import datetime

router = APIRouter(dependencies=[Depends(require_admin)])

def map_db_to_schema(db_data: dict) -> TenantConfigResponse:
    if not db_data:
        return TenantConfigResponse(
            materiality_threshold=500.0,
            risk_weights=RiskWeights(rule=0.3, stat=0.15, isolation_forest=0.15, autoencoder=0.2, lstm=0.2),
            risk_levels=RiskLevels(high_min=70, medium_min=40)
        )
    return TenantConfigResponse(
        materiality_threshold=db_data["materiality_threshold"],
        risk_weights=RiskWeights(
            rule=db_data["rule_weight"],
            stat=db_data["stat_weight"],
            isolation_forest=db_data["if_weight"],
            autoencoder=db_data["ae_weight"],
            lstm=db_data["lstm_weight"]
        ),
        risk_levels=RiskLevels(
            high_min=db_data["high_score_min"],
            medium_min=db_data["medium_score_min"]
        )
    )

@router.get("/thresholds", response_model=APIResponse[TenantConfigResponse])
async def get_thresholds(
    request: Request,
    repo: ITenantConfigRepo = Depends(get_tenant_config_repo),
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    data = await repo.get_by_tenant(tenant_id)
    schema_data = map_db_to_schema(data)
    
    return APIResponse(
        success=True,
        data=schema_data,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )

@router.put("/thresholds", response_model=APIResponse[TenantConfigResponse])
async def update_thresholds(
    body: TenantConfigUpdate,
    request: Request,
    repo: ITenantConfigRepo = Depends(get_tenant_config_repo),
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    existing = await repo.get_by_tenant(tenant_id)
    if not existing:
        existing = {
            "materiality_threshold": 500.0,
            "rule_weight": 0.3, "stat_weight": 0.15, "if_weight": 0.15, "ae_weight": 0.2, "lstm_weight": 0.2,
            "high_score_min": 70, "medium_score_min": 40
        }
    
    if body.materiality_threshold is not None:
        existing["materiality_threshold"] = body.materiality_threshold
    
    if body.risk_weights:
        existing["rule_weight"] = body.risk_weights.rule
        existing["stat_weight"] = body.risk_weights.stat
        existing["if_weight"] = body.risk_weights.isolation_forest
        existing["ae_weight"] = body.risk_weights.autoencoder
        existing["lstm_weight"] = body.risk_weights.lstm
        
    if body.risk_levels:
        existing["high_score_min"] = body.risk_levels.high_min
        existing["medium_score_min"] = body.risk_levels.medium_min
        
    updated = await repo.upsert(tenant_id, existing)
    return APIResponse(
        success=True,
        data=map_db_to_schema(updated),
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )
