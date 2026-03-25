from typing import Dict, Any, List
from app.core.interfaces.tool_interface import ITool, ToolResult
from app.core.interfaces.repo_interface import ITransactionRepo
from datetime import timedelta
import logging

logger = logging.getLogger(__name__)

class DuplicateDetectorTool(ITool):
    def __init__(self, txn_repo: ITransactionRepo):
        self._txn_repo = txn_repo

    @property
    def name(self) -> str:
        return "duplicate_detector"

    @property
    def description(self) -> str:
        return "Checks if a transaction is a potential duplicate (same amount, vendor, user within 24h)."

    async def run(self, input_data: Dict[str, Any]) -> ToolResult:
        """
        Expects amount, user_id, vendor_id, date, tenant_id.
        """
        amount = input_data.get("amount")
        user_id = input_data.get("user_id")
        vendor_id = input_data.get("vendor_id")
        date = input_data.get("date")
        tenant_id = input_data.get("tenant_id")
        current_txn_id = input_data.get("transaction_id")

        if not all([amount, user_id, vendor_id, date, tenant_id]):
            return ToolResult(score=0.0, is_anomaly=False, raw_output={"reason": "missing_data"}, confidence=0.0)

        try:
            # We'll use the repo to find similar txns
            # For simplicity, we'll assume the repo has a session we can use or we add a method
            # Since I don't want to change the interface too much, I'll use a text query if repo doesn't support it
            
            from sqlalchemy import text
            from app.infrastructure.database.session import AsyncSessionLocal
            
            async with AsyncSessionLocal() as db:
                # Find transactions with same amount, vendor, user within +/- 24h
                query = text("""
                    SELECT id FROM transactions
                    WHERE tenant_id = :tenant_id
                    AND user_id = :user_id
                    AND vendor_id = :vendor_id
                    AND amount = :amount
                    AND id != :current_id
                    AND date BETWEEN :start_date AND :end_url
                    LIMIT 1
                """)
                
                result = await db.execute(query, {
                    "tenant_id": tenant_id,
                    "user_id": user_id,
                    "vendor_id": vendor_id,
                    "amount": amount,
                    "current_id": current_txn_id,
                    "start_date": date - timedelta(hours=24),
                    "end_url": date + timedelta(hours=24)
                })
                
                match = result.fetchone()
                
                if match:
                    return ToolResult(
                        score=1.0,
                        is_anomaly=True,
                        raw_output={"duplicate_of": str(match[0]), "window": "24h"},
                        confidence=1.0
                    )
                
                return ToolResult(score=0.0, is_anomaly=False, raw_output={}, confidence=1.0)

        except Exception as e:
            logger.error(f"Duplicate detection failed: {e}")
            return ToolResult(score=0.0, is_anomaly=False, raw_output={"error": str(e)}, confidence=0.0)
