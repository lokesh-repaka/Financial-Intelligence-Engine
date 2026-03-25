from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from uuid import UUID
from datetime import datetime
from app.api.dependencies import (
    get_sql_copilot_agent, 
    get_active_tenant_id, 
    require_any_auth
)
from app.core.interfaces.agent_interface import AgentContext
from app.domain.schemas.common import APIResponse, ResponseMeta

router = APIRouter(dependencies=[Depends(require_any_auth)])

class ChatMessage(BaseModel):
    role: str # "user" | "assistant"
    content: str

class ChatRequest(BaseModel):
    question: str
    history: List[ChatMessage] = []

class ChatResponse(BaseModel):
    answer: str
    sql_used: Optional[str] = "N/A"
    results_preview: List[Dict[str, Any]] = []
    total_count: int = 0

@router.post("/chat", response_model=APIResponse[ChatResponse])
async def chat_with_copilot(
    body: ChatRequest,
    request: Request,
    agent = Depends(get_sql_copilot_agent),
    tenant_id: UUID = Depends(get_active_tenant_id)
):
    context = AgentContext(
        tenant_id=tenant_id,
        raw_data={
            "question": body.question,
            "history": [msg.model_dump() for msg in body.history]
        }
    )
    
    result = await agent.run(context)
    
    if not result.success:
        return APIResponse(
            success=False,
            error={"code": "COPILOT_ERROR", "message": result.error},
            meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
        )

    # Use .get() with fallback 'or' to handle None values
    out = result.output
    data = ChatResponse(
        answer=out.get("answer") or "I couldn't process that request.",
        sql_used=out.get("sql") or "N/A",
        results_preview=out.get("results") or [],
        total_count=out.get("total_count") or 0
    )
    
    return APIResponse(
        success=True,
        data=data,
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )
