from fastapi import APIRouter, Depends, HTTPException, Body, Request, Query
from typing import List, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
import mlflow
from mlflow.tracking import MlflowClient
from app.config import settings
from app.api.dependencies import (
    get_current_tenant_id, 
    get_db, 
    require_admin, 
    require_tenant
)
from app.domain.schemas.common import APIResponse, ResponseMeta
from datetime import datetime
import logging

logger = logging.getLogger(__name__)
router = APIRouter(dependencies=[Depends(require_admin)])

def get_mlflow_client():
    mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
    return MlflowClient()

@router.get("/", response_model=APIResponse[List[Dict[str, Any]]])
async def list_registered_models(
    request: Request,
    client: MlflowClient = Depends(get_mlflow_client)
):
    """
    List all registered models in the MLflow Model Registry.
    """
    try:
        models = client.search_registered_models()
        result = []
        for m in models:
            versions = m.latest_versions
            result.append({
                "name": m.name,
                "latest_versions": [
                    {"version": v.version, "stage": v.current_stage, "run_id": v.run_id}
                    for v in versions
                ]
            })
        return APIResponse(
            success=True,
            data=result,
            meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
        )
    except Exception as e:
        logger.error(f"Failed to list registered models: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/me/summary", response_model=APIResponse[dict], dependencies=[Depends(require_tenant)])
async def get_training_summary(
    request: Request,
    tenant_id: UUID = Depends(get_current_tenant_id),
    db: AsyncSession = Depends(get_db)
):
    """
    Returns summary info about training status and transaction threshold.
    """
    import mlflow
    from datetime import datetime
    
    mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
    client = mlflow.tracking.MlflowClient()
    
    # 1. Get last training date
    experiment = client.get_experiment_by_name(settings.MLFLOW_EXPERIMENT_NAME)
    last_date = None
    if experiment:
        runs = client.search_runs(
            experiment_ids=[experiment.experiment_id],
            order_by=["start_time DESC"],
            max_results=1
        )
        if runs:
            last_date = datetime.fromtimestamp(runs[0].info.start_time / 1000.0)
    
    if not last_date:
        last_date = datetime(2000, 1, 1)

    # 2. Count new transactions
    from app.infrastructure.database.repositories.transaction_repo import PostgresTransactionRepo
    repo = PostgresTransactionRepo(db)
    new_count = await repo.count_since(tenant_id, last_date)
    
    data = {
        "last_training_date": last_date.isoformat() if last_date.year > 2000 else None,
        "new_transactions_count": new_count,
        "retraining_threshold": settings.RETRAINING_THRESHOLD,
        "percentage_to_threshold": min(100, round((new_count / settings.RETRAINING_THRESHOLD) * 100, 1)),
        "next_scheduled_run": "Next Sunday at 00:00 UTC"
    }
    
    meta = ResponseMeta(timestamp=datetime.now(), request_id=request.state.request_id)
    return APIResponse(success=True, data=data, meta=meta)

@router.post("/train", response_model=APIResponse[dict])
async def trigger_model_retraining(
    request: Request,
    incremental: bool = Query(False),
    model_type: str = Query("all", enum=["all", "isolation_forest", "autoencoder", "lstm"])
):
    """
    Manually triggers a background task to retrain ML models.
    """
    from app.worker import train_all_models_task
    task = train_all_models_task.delay(incremental=incremental, model_type=model_type)
    meta = ResponseMeta(timestamp=datetime.now(), request_id=request.state.request_id)
    return APIResponse(
        success=True,
        data={"job_id": task.id, "status": "pending", "message": f"{'Incremental' if incremental else 'Full'} retraining for {model_type} started"},
        meta=meta
    )

@router.get("/{model_name}/versions", response_model=APIResponse[List[Dict[str, Any]]])
async def list_model_versions(
    model_name: str, 
    request: Request,
    client: MlflowClient = Depends(get_mlflow_client)
):
    """
    List all versions of a specific registered model with their metrics and data version.
    """
    try:
        versions = client.search_model_versions(f"name='{model_name}'")
        result = []
        for v in versions:
            # Fetch the run data to get metrics and params
            run = client.get_run(v.run_id)
            metrics = run.data.metrics
            params = run.data.params
            
            result.append({
                "version": v.version,
                "stage": v.current_stage,
                "run_id": v.run_id,
                "creation_timestamp": v.creation_timestamp,
                "status": v.status,
                "metrics": metrics,
                "data_hash": params.get("data_hash", "legacy")
            })
        return APIResponse(
            success=True,
            data=result,
            meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
        )
    except Exception as e:
        logger.error(f"Failed to list versions for {model_name}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/{model_name}/promote", response_model=APIResponse[dict])
async def promote_model_version(
    model_name: str,
    request: Request,
    payload: Dict[str, Any] = Body(...),
    client: MlflowClient = Depends(get_mlflow_client)
):
    """
    Promote a model version to a specific stage (e.g., 'Production', 'Staging').
    """
    version = payload.get("version")
    stage = payload.get("stage")
    
    if not version or not stage:
        raise HTTPException(status_code=400, detail="version and stage are required")

    try:
        # 1. Transition stage in MLflow
        client.transition_model_version_stage(
            name=model_name,
            version=version,
            stage=stage,
            archive_existing_versions=(stage == "Production")
        )
        
        # 2. Trigger hot reload in FastAPI if promoted to Production
        from app.api import dependencies
        if stage == "Production":
            if model_name == "IsolationForest":
                dependencies.reload_isolation_forest()
            elif model_name == "Autoencoder":
                dependencies.reload_autoencoder()
            elif model_name == "LSTMForecaster":
                dependencies.reload_lstm_forecaster()
            
        return APIResponse(
            success=True,
            data={"status": "success", "model": model_name, "version": version, "stage": stage},
            meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
        )
    except Exception as e:
        logger.error(f"Failed to promote {model_name} v{version} to {stage}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/{model_name}/rollback", response_model=APIResponse[dict])
async def rollback_model(
    model_name: str, 
    request: Request,
    client: MlflowClient = Depends(get_mlflow_client)
):
    """
    Rollback to the previous version by moving current Production to Archived
    and promoting the most recent Archived/Staging version.
    """
    try:
        versions = client.search_model_versions(f"name='{model_name}'")
        # Sort by version descending
        versions.sort(key=lambda x: int(x.version), reverse=True)
        
        production_v = next((v for v in versions if v.current_stage == "Production"), None)
        rollback_v = next((v for v in versions if v.current_stage in ["Archived", "Staging", "None"] and (not production_v or int(v.version) < int(production_v.version))), None)
        
        if not rollback_v:
            raise HTTPException(status_code=404, detail="No version found to rollback to")
            
        # 1. Archive current production
        if production_v:
            client.transition_model_version_stage(model_name, production_v.version, "Archived")
            
        # 2. Promote rollback version
        client.transition_model_version_stage(model_name, rollback_v.version, "Production")
        
        # 3. Reload
        from app.api import dependencies
        if model_name == "IsolationForest":
            dependencies.reload_isolation_forest()
        elif model_name == "Autoencoder":
            dependencies.reload_autoencoder()
        elif model_name == "LSTMForecaster":
            dependencies.reload_lstm_forecaster()
            
        return APIResponse(
            success=True,
            data={"status": "success", "model": model_name, "rolled_back_to": rollback_v.version},
            meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
        )
    except Exception as e:
        logger.error(f"Rollback failed for {model_name}: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
