from enum import Enum
from typing import Dict, Any
import logging
from app.core.interfaces.llm_interface import ILLMClient

logger = logging.getLogger(__name__)

class Intent(str, Enum):
    ANOMALY_QUERY = "ANOMALY_QUERY"         # "Show me anomalies for vendor X"
    DATA_STATS = "DATA_STATS"               # "How many transactions today?"
    CONTRACT_QUERY = "CONTRACT_QUERY"       # "What are the billing terms?" (Fact RAG)
    REMEDIATION_QUERY = "REMEDIATION_QUERY" # "How do I fix this?" (Solver RAG)
    PEER_GROUP_QUERY = "PEER_GROUP_QUERY"   # "Why is this vendor in cluster 2?"
    TREND_QUERY = "TREND_QUERY"             # "Show me spending trends for user Y"
    SYSTEM_STATUS = "SYSTEM_STATUS"         # "Is the analysis running?"
    USER_FEEDBACK = "USER_FEEDBACK"         # "This anomaly is correct"
    GENERAL_CHAT = "GENERAL_CHAT"           # "Hello", "Who are you?"

class IntentClassifier:
    def __init__(self, llm: ILLMClient):
        self._llm = llm

    async def classify(self, query: str) -> Intent:
        system_prompt = """You are an intent classifier for a financial intelligence engine. 
Classify the user query into EXACTLY ONE of the following intents:

- ANOMALY_QUERY: Searching for flagged anomalies, risks, or specific suspicious transactions.
- DATA_STATS: General aggregations like counts, sums, or averages of transactions.
- CONTRACT_QUERY: Asking about legal terms, billing limits, or contract clauses (needs RAG).
- REMEDIATION_QUERY: Asking how to resolve, fix, or investigate an anomaly (needs Solver RAG).
- PEER_GROUP_QUERY: Questions about vendor clusters, peer comparisons, or K-Means groups.
- TREND_QUERY: Questions about time-series, spending over time, or Prophet trends.
- SYSTEM_STATUS: Checking if background workers or analysis pipelines are active.
- USER_FEEDBACK: Providing input on whether an anomaly is a True or False positive.
- GENERAL_CHAT: Greetings or general questions about the system's identity.

RESPONSE FORMAT: Just the intent name in uppercase (e.g. DATA_STATS)."""

        try:
            response = await self._llm.complete(system_prompt, query)
            clean_resp = response.strip().upper()
            
            # Basic validation/fallback
            for intent in Intent:
                if intent.value in clean_resp:
                    return intent
            
            return Intent.GENERAL_CHAT
        except Exception as e:
            logger.error(f"Intent classification failed: {e}")
            return Intent.GENERAL_CHAT
