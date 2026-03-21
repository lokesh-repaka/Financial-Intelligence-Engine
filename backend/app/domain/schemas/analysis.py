from pydantic import BaseModel
from typing import List, Optional
from uuid import UUID

class AnalysisRequest(BaseModel):
    tenant_id: UUID
    transaction_ids: Optional[List[UUID]] = None
    dry_run: bool = False

class AnalysisResponse(BaseModel):
    analyzed: int
    high: int
    medium: int
    low: int
    errors: int
