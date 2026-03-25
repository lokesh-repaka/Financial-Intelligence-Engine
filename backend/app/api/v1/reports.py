from fastapi import APIRouter, Depends, Query, Request, Response, HTTPException
from fastapi.responses import StreamingResponse
from uuid import UUID
from datetime import date, datetime
from typing import Optional
import io
import logging

from app.api.dependencies import (
    get_report_service, 
    get_active_tenant_id, 
    require_any_auth
)
from app.services.report_service import ReportService
from app.domain.schemas.reports import DailyReport, WeeklyReport, ImpactReport
from app.domain.schemas.common import APIResponse, ResponseMeta

logger = logging.getLogger(__name__)
router = APIRouter(dependencies=[Depends(require_any_auth)])

@router.get("/export/pdf")
async def export_report_pdf(
    request: Request,
    type: str = Query(..., enum=["daily", "weekly"]),
    date: date = Query(...),
    service: ReportService = Depends(get_report_service),
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    """
    Export a report to a PDF file.
    """
    try:
        if type == "daily":
            report_data = await service.get_daily_report(tenant_id, date)
        else:
            report_data = await service.get_weekly_report(tenant_id, date)
            
        pdf_bytes = service.generate_pdf_report(type, report_data.model_dump())
        
        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={type}_report_{date}.pdf"}
        )
    except Exception as e:
        logger.error(f"Error exporting PDF report: {str(e)}")
        # If it's a known app exception it will be handled by the main handler,
        # but for direct responses we might want more control.
        raise

@router.get("/daily", response_model=APIResponse[DailyReport])
async def get_daily_report(
    request: Request,
    report_date: date = Query(...),
    service: ReportService = Depends(get_report_service),
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    data = await service.get_daily_report(tenant_id, report_date)
    return APIResponse(
        success=True,
        data=data,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )

@router.get("/weekly", response_model=APIResponse[WeeklyReport])
async def get_weekly_report(
    request: Request,
    week_start: date = Query(...),
    service: ReportService = Depends(get_report_service),
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    data = await service.get_weekly_report(tenant_id, week_start)
    return APIResponse(
        success=True,
        data=data,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )
