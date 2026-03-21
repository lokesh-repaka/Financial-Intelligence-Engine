import asyncio
from uuid import UUID
from app.api.dependencies import get_llm_client
from app.agents.sql_copilot_agent import SQLCopilotAgent
from app.core.interfaces.agent_interface import AgentContext

async def test_copilot(question: str, tenant_id_str: str):
    tenant_id = UUID(tenant_id_str)
    llm = get_llm_client()
    agent = SQLCopilotAgent(llm)
    
    context = AgentContext(
        tenant_id=tenant_id,
        raw_data={"question": question, "history": []}
    )
    
    print(f"Asking Copilot: {question}")
    async for step in agent.stream_run(context):
        print(f"Step: {step.get('step_type') or step.get('type')} - {step.get('content') or step.get('output')}")

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 2:
        asyncio.run(test_copilot(sys.argv[1], sys.argv[2]))
    else:
        print("Usage: python3 test_copilot.py <question> <tenant_id>")
