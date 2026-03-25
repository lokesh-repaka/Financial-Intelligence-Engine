from typing import List, Dict, Any, AsyncGenerator, Optional
from uuid import UUID
import json
import logging
from sqlalchemy import text

from app.agents.base_agent import BaseAgent
from app.core.interfaces.agent_interface import AgentContext, AgentResult
from app.core.interfaces.llm_interface import ILLMClient
from app.infrastructure.database.session import AsyncSessionLocal
from app.core.exceptions import ValidationError

from app.agents.nlp.intent_classifier import IntentClassifier, Intent
from app.agents.nlp.query_templates import QueryTemplates
from app.agents.nlp.context_chain import ContextChain
from app.agents.fact_rag_agent import FactRAGAgent
from app.agents.solver_rag_agent import SolverRAGAgent

logger = logging.getLogger(__name__)

class SQLCopilotAgent(BaseAgent):
    def __init__(self, llm: ILLMClient, fact_rag: FactRAGAgent, solver_rag: SolverRAGAgent):
        self._llm = llm
        self._classifier = IntentClassifier(llm)
        self._fact_rag = fact_rag
        self._solver_rag = solver_rag
        self._context_chain = ContextChain() # Holds its own ChatOpenAI and memory
        
        self._schema_context = """
- transactions: id (uuid), transaction_id (text), amount (numeric), date (timestamp), user_id (text), vendor_id (text), tenant_id (uuid)
- anomalies: transaction_id (uuid), risk_level (text), agent_narrative (text), hybrid_score (numeric), confidence (numeric)
- features: transaction_id (uuid), z_score (numeric), deviation_ratio (numeric), vendor_cluster_id (integer), peer_distance_score (numeric)
"""

    @property
    def name(self) -> str:
        return "SQLCopilotAgent"

    async def stream_run(self, context: AgentContext) -> AsyncGenerator[Dict[str, Any], None]:
        question = context.raw_data.get("question")
        tenant_id = context.tenant_id

        try:
            # 1. Classify Intent
            yield {"step_type": "thought", "content": "Classifying your request..."}
            intent = await self._classifier.classify(question)
            logger.info(f"SQLCopilot: Detected intent {intent}")

            # 2. Branch based on Intent
            if intent == Intent.GENERAL_CHAT:
                answer = await self._context_chain.get_response(question)
                yield {"type": "complete", "output": {"answer": answer, "intent": intent}}
                return

            if intent == Intent.CONTRACT_QUERY:
                yield {"step_type": "thought", "content": "Searching contract database (Fact RAG)..."}
                evidence = await self._fact_rag.get_evidence(tenant_id, question)
                context_data = json.dumps(evidence, default=str) if evidence else "No matching contract terms found."
                answer = await self._context_chain.get_response(question, context_data=context_data)
                yield {"type": "complete", "output": {"answer": answer, "intent": intent, "evidence": evidence}}
                return

            if intent == Intent.REMEDIATION_QUERY:
                yield {"step_type": "thought", "content": "Looking up remediation playbooks (Solver RAG)..."}
                playbook = await self._solver_rag.get_remediation(tenant_id, question)
                context_data = json.dumps(playbook, default=str) if playbook else "No specific playbook found for this issue."
                answer = await self._context_chain.get_response(question, context_data=context_data)
                yield {"type": "complete", "output": {"answer": answer, "intent": intent, "playbook": playbook}}
                return

            # 3. Handle Data Queries (ANOMALY_QUERY, DATA_STATS, etc.)
            yield {"step_type": "thought", "content": f"Generating data query for {intent}..."}
            
            # Use templates + refinement
            template_sql = QueryTemplates.get_template(intent)
            sql = await self._refine_sql(question, template_sql, intent, tenant_id)
            
            self._validate_sql(sql, tenant_id)
            results = await self._execute_query(sql)
            
            yield {"step_type": "thought", "content": "Synthesizing answer from data..."}
            context_data = json.dumps(results[:10], default=str)
            answer = await self._context_chain.get_response(question, context_data=context_data)

            yield {
                "type": "complete",
                "output": {
                    "answer": answer,
                    "sql": sql,
                    "results": results[:10],
                    "total_count": len(results),
                    "intent": intent
                }
            }

        except Exception as e:
            logger.error(f"SQLCopilotAgent failure: {str(e)}")
            yield {"type": "error", "content": str(e)}

    async def _refine_sql(self, question: str, template: Optional[str], intent: Intent, tenant_id: UUID) -> str:
        """Asks LLM to adapt the template or generate fresh SQL if template missing."""
        sys_context = QueryTemplates.get_system_context(intent)
        
        prompt = f"""You are a PostgreSQL expert. Generate a SQL query for the following request.
Schema: {self._schema_context}
Tenant ID: {tenant_id}
Intent Context: {sys_context}
Base Template: {template or "None"}

User Request: {question}

Rules:
- Return ONLY the SQL string.
- ALWAYS include WHERE tenant_id = '{tenant_id}'.
- If using template, fill in specific filters (like vendor_id) from the request.
- Use ILIKE for text matches.
- Limit 50."""

        sql = await self._llm.complete("", prompt)
        return sql.strip().replace("```sql", "").replace("```", "").replace(";", "")

    async def _execute_query(self, sql: str) -> List[Dict]:
        async with AsyncSessionLocal() as db:
            result = await db.execute(text(sql))
            return [dict(row._asdict()) for row in result.all()]

    def _validate_sql(self, sql: str, tenant_id: UUID):
        forbidden = ["INSERT", "UPDATE", "DELETE", "DROP", "TRUNCATE"]
        if any(f in sql.upper() for f in forbidden):
            raise ValidationError("Only SELECT queries are permitted.")
        if str(tenant_id) not in sql:
            # Note: The prompt tells LLM to include it, but we double check here.
            # If the LLM generates a query without the literal UUID string, we block it for safety.
            raise ValidationError("Tenant security filter missing.")
