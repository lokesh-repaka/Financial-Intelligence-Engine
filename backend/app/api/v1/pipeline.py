from fastapi import APIRouter, Depends, Request, BackgroundTasks, WebSocket, WebSocketDisconnect, Query
import pandas as pd
import io
import logging
from app.api.dependencies import (
    get_feature_pipeline, 
    get_active_tenant_id, 
    get_investigator_agent, 
    get_transaction_repo, 
    get_agent_log_repo,
    get_model_readiness_service,
    get_feature_repo,
    require_any_auth
)
from app.core.interfaces.agent_interface import AgentContext
from app.domain.schemas.feature import FeatureRequest
from app.domain.schemas.common import APIResponse, ResponseMeta
from datetime import datetime
from uuid import UUID
from app.domain.schemas.analysis import AnalysisRequest, AnalysisResponse
from app.services.model_readiness_service import ModelReadinessService, ModelPaths
import asyncio
from celery.result import AsyncResult
from app.worker import run_full_pipeline_task

router = APIRouter(dependencies=[Depends(require_any_auth)])
logger = logging.getLogger(__name__)

@router.get("/model-readiness", response_model=APIResponse[dict])
async def get_model_readiness(
    request: Request,
    tenant_id: UUID = Depends(get_active_tenant_id),
    feature_repo = Depends(get_feature_repo),
    txn_repo = Depends(get_transaction_repo)
):
    """
    Checks the current readiness of all 3 ML models for the tenant.
    Does NOT trigger training.
    """
    # We use a lightweight check here (just check files exist and loadable)
    from ml_training.constants import (
        ISOLATION_FOREST_FILENAME, ISOLATION_FOREST_SCALER,
        AUTOENCODER_FILENAME, AUTOENCODER_SCALER, AUTOENCODER_THRESHOLD,
        LSTM_FILENAME, LSTM_SCALER, LSTM_METADATA,
        get_model_file_path, get_foundation_file_path
    )
    from ml_training.model_validator import (
        validate_isolation_forest, validate_autoencoder, validate_lstm
    )
    
    tid = str(tenant_id)
    
    def check_model(key):
        if key == "if":
            p = get_model_file_path(tid, ISOLATION_FOREST_FILENAME)
            s = get_model_file_path(tid, ISOLATION_FOREST_SCALER)
            res = validate_isolation_forest(p, s)
            if res.is_valid: return "tenant"
            
            p_f = get_foundation_file_path(ISOLATION_FOREST_FILENAME)
            s_f = get_foundation_file_path(ISOLATION_FOREST_SCALER)
            if validate_isolation_forest(p_f, s_f).is_valid: return "foundation"
            return "unavailable"
            
        if key == "ae":
            p = get_model_file_path(tid, AUTOENCODER_FILENAME)
            s = get_model_file_path(tid, AUTOENCODER_SCALER)
            t = get_model_file_path(tid, AUTOENCODER_THRESHOLD)
            if validate_autoencoder(p, s, t).is_valid: return "tenant"
            
            p_f = get_foundation_file_path(AUTOENCODER_FILENAME)
            s_f = get_foundation_file_path(AUTOENCODER_SCALER)
            t_f = get_foundation_file_path(AUTOENCODER_THRESHOLD)
            if validate_autoencoder(p_f, s_f, t_f).is_valid: return "foundation"
            return "unavailable"
            
        if key == "lstm":
            p = get_model_file_path(tid, LSTM_FILENAME)
            s = get_model_file_path(tid, LSTM_SCALER)
            m = get_model_file_path(tid, LSTM_METADATA)
            if validate_lstm(p, s, m).is_valid: return "tenant"
            
            p_f = get_foundation_file_path(LSTM_FILENAME)
            s_f = get_foundation_file_path(LSTM_SCALER)
            m_f = get_foundation_file_path(LSTM_METADATA)
            if validate_lstm(p_f, s_f, m_f).is_valid: return "foundation"
            return "unavailable"

    status = {
        "isolation_forest": check_model("if"),
        "autoencoder": check_model("ae"),
        "lstm": check_model("lstm")
    }
    
    return APIResponse(
        success=True,
        data=status,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )

@router.websocket("/ws/{tenant_id}")
async def pipeline_websocket(
    websocket: WebSocket, 
    tenant_id: UUID,
    agent = Depends(get_investigator_agent),
    txn_repo = Depends(get_transaction_repo),
):
    await websocket.accept()
    
    try:
        while True:
            data = await websocket.receive_json()
            action = data.get("action")
            
            if action == "analyze":
                txn_ids = data.get("transaction_ids", [])
                
                if not txn_ids:
                    unanalyzed = await txn_repo.get_unanalyzed_ids(tenant_id)
                    txn_ids = [str(tid) for tid in unanalyzed[:5]]
                
                if not txn_ids:
                    await websocket.send_json({"type": "info", "content": "Initializing monitoring for background process..."})
                    continue
                
                for tid_str in txn_ids:
                    tid = UUID(tid_str)
                    context = AgentContext(
                        transaction_id=tid,
                        tenant_id=tenant_id,
                        metadata={"dry_run": data.get("dry_run", False)}
                    )
                    
                    async for step in agent.stream_run(context):
                        await websocket.send_json({
                            "transaction_id": str(tid),
                            **step
                        })
                
                await websocket.send_json({"type": "complete"})
            
            elif action == "ping":
                await websocket.send_json({"type": "pong"})
                
    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "content": str(e)})
            await websocket.close()
        except:
            pass

@router.post("/features", response_model=APIResponse[dict])
async def compute_features(
    body: FeatureRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    pipeline = Depends(get_feature_pipeline),
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    # If admin provides a tenant_id in body, use it, otherwise use query/token derived one
    target_id = body.tenant_id or tenant_id

    background_tasks.add_task(pipeline.run, target_id, body.recompute_all)
    
    meta = ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    return APIResponse(
        success=True,
        data={"message": "Feature computation started in background"},
        meta=meta
    )

@router.post("/analyze", response_model=APIResponse[AnalysisResponse])
async def analyze_transactions(
    body: AnalysisRequest,
    request: Request,
    agent = Depends(get_investigator_agent),
    txn_repo = Depends(get_transaction_repo),
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    target_ids = body.transaction_ids
    if target_ids is None:
        target_ids = await txn_repo.get_unanalyzed_ids(tenant_id)
    
    batch_size = 50
    results = {
        "analyzed": 0, "high": 0, "medium": 0, "low": 0, "errors": 0
    }
    
    for i in range(0, len(target_ids), batch_size):
        batch = target_ids[i:i+batch_size]
        
        async def process_one(tid):
            context = AgentContext(
                transaction_id=tid,
                tenant_id=tenant_id,
                metadata={"dry_run": body.dry_run}
            )
            return await agent.run(context)
        
        tasks = [process_one(tid) for tid in batch]
        batch_results = await asyncio.gather(*tasks)
        
        for res in batch_results:
            if res.success:
                results["analyzed"] += 1
                risk = res.output.get("risk_level", "").lower()
                if risk in results:
                    results[risk] += 1
            else:
                results["errors"] += 1
                
    meta = ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    return APIResponse(
        success=True,
        data=AnalysisResponse(**results),
        meta=meta
    )

@router.post("/run", response_model=APIResponse[dict])
async def trigger_full_pipeline(
    request: Request,
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    task = run_full_pipeline_task.delay(str(tenant_id))
    meta = ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    return APIResponse(
        success=True,
        data={"job_id": task.id, "status": "pending"},
        meta=meta
    )

@router.get("/status/{job_id}", response_model=APIResponse[dict])
async def get_job_status(
    job_id: str,
    request: Request,
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    task_result = AsyncResult(job_id)
    result = {
        "job_id": job_id, "status": task_result.status, "progress": 0, "message": ""
    }
    if task_result.status == 'PROGRESS':
        result["progress"] = task_result.info.get("progress", 0)
        result["message"] = task_result.info.get("message", "")
    elif task_result.status == 'STARTED':
        result["message"] = "Analysis started..."
    elif task_result.status == 'RETRY':
        result["message"] = "Retrying after transient worker error..."
        if isinstance(task_result.info, dict):
            result["error"] = str(task_result.info.get("exc", ""))
        else:
            result["error"] = str(task_result.info or "")
    elif task_result.status == 'SUCCESS':
        result["progress"] = 100
        result["result"] = task_result.result
        if isinstance(task_result.result, dict):
            if "failed" in task_result.result:
                result["message"] = f"Completed with {task_result.result.get('failed', 0)} failed transactions."
            if "models" in task_result.result:
                result["models"] = task_result.result["models"]
    elif task_result.status == 'FAILURE':
        result["error"] = str(task_result.result)
        result["message"] = "Analysis job failed."
        
    meta = ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    return APIResponse(success=True, data=result, meta=meta)
