from abc import ABC, abstractmethod
from pydantic import BaseModel
from typing import List, Optional, Dict, Any, AsyncGenerator
from uuid import UUID

class AgentContext(BaseModel):
    transaction_id: Optional[UUID] = None
    raw_data: Optional[Dict[str, Any]] = None
    tenant_id: Optional[UUID] = None
    metadata: Dict[str, Any] = {}

class AgentResult(BaseModel):
    success: bool
    output: Dict[str, Any]
    thoughts: List[Dict[str, Any]] = []    # Reasoning log items
    error: Optional[str] = None

class IAgent(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """Name of the agent."""
        pass

    @abstractmethod
    async def run(self, context: AgentContext) -> AgentResult:
        """Execute the agent."""
        pass

    @abstractmethod
    async def stream_run(self, context: AgentContext) -> AsyncGenerator[Dict[str, Any], None]:
        """Stream reasoning steps."""
        pass
