from datetime import datetime
from typing import Dict, Any, AsyncGenerator
from app.core.interfaces.agent_interface import IAgent, AgentContext, AgentResult

class BaseAgent(IAgent):
    """
    Base agent providing a default standard run() implementation 
     that delegates to the specialized stream_run() method.
    """
    
    async def run(self, context: AgentContext) -> AgentResult:
        thoughts = []
        async for step in self.stream_run(context):
            # 1. Handle completion
            if step.get("type") == "complete":
                return AgentResult(
                    success=True, 
                    output=step.get("output", {}), 
                    thoughts=thoughts
                )
            
            # 2. Handle errors
            if step.get("type") == "error":
                return AgentResult(
                    success=False, 
                    output={}, 
                    thoughts=thoughts, 
                    error=step.get("content")
                )
            
            # 3. Accumulate full step logs (thought, action, observation)
            if step.get("step_type"):
                # Ensure timestamp for frontend
                if "created_at" not in step:
                    step["created_at"] = datetime.now().isoformat()
                thoughts.append(step)
                
        return AgentResult(success=False, output={}, thoughts=thoughts, error="Stream ended without completion signal")
