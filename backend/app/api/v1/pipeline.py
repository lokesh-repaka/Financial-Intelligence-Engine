from fastapi import APIRouter, Depends, Request, BackgroundTasks, WebSocket, WebSocketDisconnect
import pandas as pd
import io
import logging
from app.api.dependencies import get_feature_pipeline, get_current_tenant, get_investigator_agent, get_transaction_repo, get_agent_log_repo
from app.core.interfaces.agent_interface import AgentContext
from app.domain.schemas.feature import FeatureRequest
from app.domain.schemas.common import APIResponse, ResponseMeta
from datetime import datetime
from uuid import UUID
from app.domain.schemas.analysis import AnalysisRequest, AnalysisResponse
import asyncio
from celery.result import AsyncResult
from app.worker import run_full_pipeline_task

router = APIRouter()
logger = logging.getLogger(__name__)

@router.websocket("/ws/{tenant_id}")
async def pipeline_websocket(
    websocket: WebSocket, 
    tenant_id: UUID,
    agent = Depends(get_investigator_agent),
    txn_repo = Depends(get_transaction_repo)
):
    await websocket.accept()
    
    try:
        while True:
            data = await websocket.receive_json()
            action = data.get("action")
            
            if action == "analyze":
                txn_ids = data.get("transaction_ids", [])
                
                # If no IDs provided, find unanalyzed ones
                if not txn_ids:
                    unanalyzed = await txn_repo.get_unanalyzed_ids(tenant_id)
                    # For live demo, limit to 5 to avoid overwhelming the socket
                    txn_ids = [str(tid) for tid in unanalyzed[:5]]
                
                if not txn_ids:
                    await websocket.send_json({"type": "info", "content": "Initializing monitoring for background process..."})
                    continue # Wait for logs instead of sending 'complete'
                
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
    tenant_id: UUID = Depends(get_current_tenant)
):
    if body.tenant_id != tenant_id:
        body.tenant_id = tenant_id

    background_tasks.add_task(pipeline.run, body.tenant_id, body.recompute_all)
    
    meta = ResponseMeta(timestamp=datetime.now(), request_id=request.state.request_id)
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
    tenant_id: UUID = Depends(get_current_tenant)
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
                
    meta = ResponseMeta(timestamp=datetime.now(), request_id=request.state.request_id)
    return APIResponse(
        success=True,
        data=AnalysisResponse(**results),
        meta=meta
    )

@router.post("/run", response_model=APIResponse[dict])
async def trigger_full_pipeline(
    request: Request,
    tenant_id: UUID = Depends(get_current_tenant)
):
    task = run_full_pipeline_task.delay(str(tenant_id))
    meta = ResponseMeta(timestamp=datetime.now(), request_id=request.state.request_id)
    return APIResponse(
        success=True,
        data={"job_id": task.id, "status": "pending"},
        meta=meta
    )

@router.get("/status/{job_id}", response_model=APIResponse[dict])
async def get_job_status(
    job_id: str,
    request: Request,
    tenant_id: UUID = Depends(get_current_tenant)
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
        if isinstance(task_result.result, dict) and "failed" in task_result.result:
            result["message"] = f"Completed with {task_result.result.get('failed', 0)} failed transactions."
    elif task_result.status == 'FAILURE':
        result["error"] = str(task_result.result)
        result["message"] = "Analysis job failed."
        
    meta = ResponseMeta(timestamp=datetime.now(), request_id=request.state.request_id)
    return APIResponse(success=True, data=result, meta=meta)
