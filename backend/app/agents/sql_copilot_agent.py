from typing import List, Dict, Any, AsyncGenerator, Optional
from uuid import UUID
import sqlparse
import logging
import json
from sqlalchemy import text
from app.agents.base_agent import BaseAgent
from app.core.interfaces.agent_interface import AgentContext, AgentResult
from app.core.interfaces.llm_interface import ILLMClient
from app.infrastructure.database.session import AsyncSessionLocal
from app.core.exceptions import ValidationError

logger = logging.getLogger(__name__)

class SQLCopilotAgent(BaseAgent):
    def __init__(self, llm: ILLMClient):
        self._llm = llm
        self._schema_context = """
- transactions: id (uuid), transaction_id (text), amount (numeric), date (timestamp), user_id (text), vendor_id (text), tenant_id (uuid)
- anomalies: transaction_id (uuid), risk_level (text), agent_narrative (text), hybrid_score (numeric), rule_score (numeric), stat_score (numeric), ml_score (numeric)
- features: transaction_id (uuid), z_score (numeric), deviation_ratio (numeric), user_avg_amount (numeric), is_weekend (boolean), txn_count_last_24h (integer)

Rules:
1. For data questions, generate a SELECT query.
2. ALWAYS include: WHERE transactions.tenant_id = '{tenant_id}'
3. JOIN anomalies/features with transactions on transaction_id = transactions.id.
4. If asked 'Why' or about risk/anomaly details, you MUST SELECT ALL diagnostic fields: 
   - From transactions: amount, user_id
   - From anomalies: risk_level, hybrid_score, rule_score, stat_score, ml_score, agent_narrative
   - From features: z_score, deviation_ratio, user_avg_amount, is_weekend, txn_count_last_24h
5. Use ILIKE for text matches. Limit 50.
"""

    @property
    def name(self) -> str:
        return "SQLCopilotAgent"

    async def stream_run(self, context: AgentContext) -> AsyncGenerator[Dict[str, Any], None]:
        question = context.raw_data.get("question")
        history = context.raw_data.get("history", [])
        tenant_id = context.tenant_id

        try:
            # 1. Classify Intent (Greeting vs Query)
            intent_prompt = f"User asked: '{question}'. Reply with 'CHAT' if it's a greeting/how are you, or 'QUERY' if it's about data/anomalies. Answer only with one word."
            intent = (await self._llm.complete("", intent_prompt)).strip().upper()

            if "CHAT" in intent:
                # Handle simple conversation
                answer = await self._llm.complete("You are FinIntel Copilot. Provide a brief, friendly response to the greeting.", question)
                yield {"type": "complete", "output": {"answer": answer, "sql": None, "results": [], "total_count": 0}}
                return

            # 2. Handle Data Query
            yield {"step_type": "thought", "content": f"Translating your question into a database search..."}
            sql = await self._generate_sql(question, history, tenant_id)
            
            self._validate_sql(sql, tenant_id)
            results = await self._execute_query(sql, tenant_id)
            
            # 3. Summarize Result
            yield {"step_type": "thought", "content": "Analyzing and summarizing the records found..."}
            answer = await self._generate_summary(question, results)

            yield {
                "type": "complete",
                "output": {
                    "answer": answer,
                    "sql": sql,
                    "results": results[:10],
                    "total_count": len(results)
                }
            }

        except Exception as e:
            logger.error(f"SQLCopilotAgent failure: {str(e)}")
            yield {"type": "error", "content": str(e)}

    async def _generate_sql(self, question: str, history: List[Dict], tenant_id: UUID) -> str:
        sys = f"You are a PostgreSQL expert. Return ONLY the SQL query for this schema:\n{self._schema_context}\nTenant: {tenant_id}"
        user = f"Question: {question}\nSQL:"
        sql = await self._llm.complete(sys, user)
        return sql.strip().replace("```sql", "").replace("```", "").replace(";", "")

    async def _execute_query(self, sql: str, tenant_id: UUID) -> List[Dict]:
        async with AsyncSessionLocal() as db:
            result = await db.execute(text(sql))
            return [dict(row._asdict()) for row in result.all()]

    async def _generate_summary(self, question: str, results: List[Dict]) -> str:
        if not results:
            return "I couldn't find any matching records in the database. Try adjusting your filters (e.g. 'high risk' or 'amount > 1000')."
        
        sys = """You are a senior financial risk analyst. 
Summarize the results using the diagnostic signals provided (Amount, Z-score, Scores, etc.).
If 'agent_narrative' is present, use it as the primary explanation but supplement it with the raw numbers.
Always be deterministic and grounded in the data. No hallucination."""

        user = f"Question: {question}\nData (JSON): {json.dumps(results[:5], default=str)}\nSummary:"
        return await self._llm.complete(sys, user)

    def _validate_sql(self, sql: str, tenant_id: UUID):
        forbidden = ["INSERT", "UPDATE", "DELETE", "DROP", "TRUNCATE"]
        if any(f in sql.upper() for f in forbidden):
            raise ValidationError("Only SELECT queries are permitted.")
        if str(tenant_id) not in sql:
            raise ValidationError("Tenant security filter missing.")
