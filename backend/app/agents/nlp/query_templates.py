from typing import Dict, Any, List, Optional
from app.agents.nlp.intent_classifier import Intent

class QueryTemplates:
    # Pre-defined safe SQL snippets
    TEMPLATES = {
        Intent.ANOMALY_QUERY: """
            SELECT t.date, t.vendor_id, t.amount, a.risk_level, a.hybrid_score, a.agent_narrative
            FROM transactions t
            JOIN anomalies a ON t.id = a.transaction_id
            WHERE t.tenant_id = :tenant_id
            AND a.risk_level IN ('Medium', 'High')
            ORDER BY a.hybrid_score DESC
            LIMIT 10;
        """,
        Intent.DATA_STATS: """
            SELECT 
                COUNT(*) as total_txns, 
                SUM(amount) as total_spend, 
                AVG(amount) as avg_spend
            FROM transactions
            WHERE tenant_id = :tenant_id
            AND date >= (now() - interval '30 days');
        """,
        Intent.TREND_QUERY: """
            SELECT date_trunc('day', date) as day, SUM(amount) as daily_spend
            FROM transactions
            WHERE tenant_id = :tenant_id
            GROUP BY 1
            ORDER BY day DESC
            LIMIT 30;
        """,
        Intent.PEER_GROUP_QUERY: """
            SELECT t.vendor_id, f.vendor_cluster_id, f.peer_distance_score, AVG(t.amount) as avg_amt
            FROM transactions t
            JOIN features f ON t.id = f.transaction_id
            WHERE t.tenant_id = :tenant_id
            GROUP BY 1, 2, 3
            LIMIT 20;
        """
    }

    @classmethod
    def get_template(cls, intent: Intent) -> Optional[str]:
        return cls.TEMPLATES.get(intent)

    @classmethod
    def get_system_context(cls, intent: Intent) -> str:
        """Instruction for LLM on how to refine the template if needed."""
        if intent == Intent.ANOMALY_QUERY:
            return "The user is looking for anomalies. Use the provided JOIN between transactions and anomalies. Filter by vendor_id or amount if the user specified them."
        if intent == Intent.DATA_STATS:
            return "The user wants general statistics. Use aggregates like COUNT, SUM, AVG. The table name is 'transactions'."
        return "Generate a standard SQL query using the provided schema. Always include 'tenant_id = :tenant_id' in the WHERE clause."
