from pydantic import BaseModel, ConfigDict
from typing import TypeVar, Generic, Optional, List, Dict, Any
from datetime import datetime

T = TypeVar("T")

class ErrorDetail(BaseModel):
    code: str      # e.g. "VALIDATION_ERROR", "LLM_ERROR", "NOT_FOUND"
    message: str
    details: Optional[Dict[str, Any]] = None

class ResponseMeta(BaseModel):
    timestamp: datetime
    request_id: str    # UUID, injected by middleware

class APIResponse(BaseModel, Generic[T]):
    success: bool
    data: Optional[T] = None
    error: Optional[ErrorDetail] = None
    meta: ResponseMeta

class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int
    pages: int
