from typing import Dict, Any, List, Optional
from sqlalchemy import select, func, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID
from datetime import datetime, timedelta
from app.domain.models.transaction import Transaction
from app.domain.models.anomaly import Anomaly

async def get_user_peer_group_stats(db: AsyncSession, tenant_id: UUID, user_id: str) -> Dict[str, Any]:
    """
    Look up average transaction amounts for the user's peer group (users with similar transaction types).
    """
    # 1. Get user's primary transaction types
    type_query = (
        select(Transaction.transaction_type, func.count(Transaction.id))
        .where(Transaction.tenant_id == tenant_id)
        .where(Transaction.user_id == user_id)
        .group_by(Transaction.transaction_type)
        .order_by(desc(func.count(Transaction.id)))
        .limit(1)
    )
    type_res = await db.execute(type_query)
    primary_type = type_res.first()
    
    if not primary_type:
        return {}

    # 2. Get peer stats for that type
    peer_query = (
        select(func.avg(Transaction.amount), func.stddev(Transaction.amount))
        .where(Transaction.tenant_id == tenant_id)
        .where(Transaction.transaction_type == primary_type[0])
    )
    peer_res = await db.execute(peer_query)
    avg, std = peer_res.first()
    
    return {
        "peer_avg_amount": float(avg or 0),
        "peer_std_amount": float(std or 0),
        "transaction_type": primary_type[0]
    }

async def get_vendor_risk_history(db: AsyncSession, tenant_id: UUID, vendor_id: str) -> Dict[str, Any]:
    """
    Look up historical risk levels for a specific vendor across the whole tenant.
    """
    query = (
        select(Anomaly.risk_level, func.count(Anomaly.id))
        .join(Transaction, Anomaly.transaction_id == Transaction.id)
        .where(Transaction.tenant_id == tenant_id)
        .where(Transaction.vendor_id == vendor_id)
        .group_by(Anomaly.risk_level)
    )
    res = await db.execute(query)
    results = dict(res.all())
    
    total = sum(results.values())
    return {
        "vendor_id": vendor_id,
        "total_anomalies": total,
        "high_risk_count": results.get("High", 0),
        "risk_distribution": results
    }
