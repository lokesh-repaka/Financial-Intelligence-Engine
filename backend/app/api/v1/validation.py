from fastapi import APIRouter, Depends, HTTPException, Request
from typing import List, Dict, Any, Optional
import os
import json
from datetime import datetime
from app.services.data_validation_service import DataValidationService, ValidationResult
from app.api.dependencies import get_data_validation_service, require_admin
from app.domain.schemas.common import APIResponse, ResponseMeta

router = APIRouter(dependencies=[Depends(require_admin)])

@router.get("/latest-report", response_model=APIResponse[dict])
async def get_latest_validation_report(
    request: Request,
    service: DataValidationService = Depends(get_data_validation_service)
):
    """
    Returns the most recent validation report.
    """
    report_dir = service.report_dir
    if not os.path.exists(report_dir):
        return APIResponse(
            success=True, 
            data={"status": "no_reports"},
            meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
        )

    reports = [f for f in os.listdir(report_dir) if f.endswith(".json")]
    if not reports:
        return APIResponse(
            success=True, 
            data={"status": "no_reports"},
            meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
        )

    # Sort by filename (contains timestamp)
    reports.sort(reverse=True)
    latest_report_path = os.path.join(report_dir, reports[0])

    try:
        with open(latest_report_path, "r") as f:
            report_data = json.load(f)
        return APIResponse(
            success=True,
            data=report_data,
            meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read report: {str(e)}")

@router.get("/history", response_model=APIResponse[List[dict]])
async def list_validation_history(
    request: Request,
    service: DataValidationService = Depends(get_data_validation_service)
):
    """
    Returns a history of recent validation runs.
    """
    report_dir = service.report_dir
    if not os.path.exists(report_dir):
        return APIResponse(
            success=True, 
            data=[],
            meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
        )

    reports = [f for f in os.listdir(report_dir) if f.endswith(".json")]
    reports.sort(reverse=True)
    
    history = []
    for r in reports[:10]: # Last 10
        try:
            with open(os.path.join(report_dir, r), "r") as f:
                data = json.load(f)
                history.append({
                    "filename": r,
                    "suite": data.get("suite_name"),
                    "passed": data.get("passed"),
                    "severity": data.get("severity"),
                    "timestamp": data.get("timestamp"),
                    "failed_count": data.get("failed_expectations")
                })
        except:
            continue
            
    return APIResponse(
        success=True,
        data=history,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )
