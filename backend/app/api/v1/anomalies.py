from fastapi import APIRouter, Depends, Query, HTTPException, Request
from uuid import UUID
from typing import Optional, List
from app.api.dependencies import (
    get_dashboard_service, 
    get_active_tenant_id, 
    get_db, 
    require_any_auth
)
from app.infrastructure.database.session import AsyncSession
from app.services.dashboard_service import DashboardService
from app.domain.schemas.dashboard import AnomalyListItem, AnomalyDetail, AgentLogItem
from app.domain.schemas.common import APIResponse, ResponseMeta, PaginatedResponse
from app.domain.models.anomaly import Anomaly
from app.domain.models.transaction import Transaction
from app.domain.models.feature import Feature
from app.domain.models.agent_log import AgentLog
from app.domain.schemas.feedback import FeedbackCreate, FeedbackResponse
from app.domain.models.anomaly_feedback import AnomalyFeedback
from sqlalchemy import select
from datetime import datetime
import math

from fastapi.responses import StreamingResponse
import io
import csv

router = APIRouter(dependencies=[Depends(require_any_auth)])

@router.get("/export/csv")
async def export_anomalies_csv(
    risk_level: Optional[str] = Query(None, enum=["High", "Medium", "Low"]),
    service: DashboardService = Depends(get_dashboard_service),
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    """
    Export all flagged anomalies to a CSV file.
    """
    data = await service.get_all_anomalies_for_export(tenant_id, risk_level)
    
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=[
        "date", "transaction_id", "user_id", "vendor_id", "amount", 
        "hybrid_score", "risk_level", "confidence", "agent_narrative"
    ])
    
    writer.writeheader()
    for row in data:
        # Format date for CSV
        if isinstance(row["date"], datetime):
            row["date"] = row["date"].strftime("%Y-%m-%d %H:%M:%S")
        writer.writerow(row)
    
    output.seek(0)
    
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode()),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=anomalies_export.csv"}
    )

@router.get("", response_model=APIResponse[PaginatedResponse[AnomalyListItem]])
async def list_anomalies(
    request: Request,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    risk_level: Optional[str] = Query(None, enum=["High", "Medium", "Low"]),
    sort_by: str = "hybrid_score",
    order: str = Query("desc", enum=["asc", "desc"]),
    service: DashboardService = Depends(get_dashboard_service),
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    items, total = await service.get_anomalies(tenant_id, page, limit, risk_level, sort_by, order)
    
    pages = math.ceil(total / limit) if total > 0 else 1
    
    data = PaginatedResponse(
        items=items,
        total=total,
        page=page,
        pages=pages
    )
    
    return APIResponse(
        success=True,
        data=data,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )

@router.post("/{anomaly_id}/feedback", response_model=APIResponse[FeedbackResponse])
async def submit_anomaly_feedback(
    anomaly_id: UUID,
    feedback_in: FeedbackCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    """
    Submit feedback for an anomaly (True Positive / False Positive).
    """
    # 1. Verify anomaly belongs to tenant
    query = (
        select(Anomaly)
        .join(Transaction, Anomaly.transaction_id == Transaction.id)
        .where(Anomaly.id == anomaly_id)
        .where(Transaction.tenant_id == tenant_id)
    )
    res = await db.execute(query)
    anomaly = res.scalar_one_or_none()
    if not anomaly:
        raise HTTPException(status_code=404, detail="Anomaly not found")

    # 2. Check if feedback already exists
    existing_query = select(AnomalyFeedback).where(AnomalyFeedback.anomaly_id == anomaly_id)
    existing_res = await db.execute(existing_query)
    existing_feedback = existing_res.scalar_one_or_none()

    if existing_feedback:
        # Update existing
        existing_feedback.feedback_type = feedback_in.feedback_type
        existing_feedback.comment = feedback_in.comment
        existing_feedback.created_at = datetime.utcnow()
        feedback_model = existing_feedback
    else:
        # Create new
        feedback_model = AnomalyFeedback(
            anomaly_id=anomaly_id,
            tenant_id=tenant_id,
            feedback_type=feedback_in.feedback_type,
            comment=feedback_in.comment
        )
        db.add(feedback_model)

    await db.commit()
    await db.refresh(feedback_model)

    meta = ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    return APIResponse(success=True, data=FeedbackResponse.model_validate(feedback_model), meta=meta)

@router.get("/{anomaly_id}", response_model=APIResponse[AnomalyDetail])
async def get_anomaly_detail(
    anomaly_id: UUID,
    request: Request,
    db: AsyncSession = Depends(get_db),
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    query = (
        select(Anomaly, Transaction)
        .join(Transaction, Anomaly.transaction_id == Transaction.id)
        .where(Anomaly.id == anomaly_id)
        .where(Transaction.tenant_id == tenant_id)
    )
    exec_res = await db.execute(query)
    result = exec_res.first()
    if not result:
        raise HTTPException(status_code=404, detail="Anomaly not found")
    
    anomaly_model, txn_model = result
    
    feat_query = select(Feature).where(Feature.transaction_id == txn_model.id)
    feat_model = (await db.execute(feat_query)).scalar_one_or_none()
    
    log_query = (
        select(AgentLog)
        .where(AgentLog.transaction_id == txn_model.id)
        .order_by(AgentLog.created_at.asc())
    )
    log_results = (await db.execute(log_query)).scalars().all()
    
    anomaly_list_item = AnomalyListItem(
        id=anomaly_model.id,
        transaction_id=txn_model.id,
        amount=txn_model.amount,
        date=txn_model.date,
        user_id=txn_model.user_id,
        vendor_id=txn_model.vendor_id,
        hybrid_score=float(anomaly_model.hybrid_score),
        risk_level=anomaly_model.risk_level,
        rule_score=float(anomaly_model.rule_score or 0),
        stat_score=float(anomaly_model.stat_score or 0),
        ml_score=float(anomaly_model.ml_score or 0),
        confidence=float(anomaly_model.confidence),
        is_flagged=anomaly_model.is_flagged
    )
    
    features_dict = {}
    if feat_model:
        for key in ["z_score", "rolling_avg_30d", "deviation_ratio", "user_avg_amount", 
                    "user_std_amount", "amount_vs_user_avg", "amount_vs_vendor_avg", 
                    "amount_vs_account_avg", "freq_ratio"]:
            val = getattr(feat_model, key, None)
            if val is not None:
                features_dict[key] = float(val)
        
        for key in ["day_of_week", "hour_of_day", "is_weekend", "is_month_end", 
                    "txn_count_last_24h", "txn_count_last_7d"]:
            features_dict[key] = getattr(feat_model, key, None)
            
    detail = AnomalyDetail(
        anomaly=anomaly_list_item,
        transaction={
            "transaction_id": txn_model.transaction_id,
            "amount": float(txn_model.amount),
            "date": txn_model.date.isoformat(),
            "user_id": txn_model.user_id,
            "vendor_id": txn_model.vendor_id,
            "transaction_type": txn_model.transaction_type,
            "account_id": txn_model.account_id
        },
        features=features_dict,
        agent_narrative=anomaly_model.agent_narrative,
        tools_used=anomaly_model.tools_used or [],
        agent_thoughts=[AgentLogItem(step_type=l.step_type, content=l.content, created_at=l.created_at) for l in log_results]
    )
    
    return APIResponse(
        success=True,
        data=detail,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )
