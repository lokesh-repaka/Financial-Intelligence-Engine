from typing import List, Dict, Any, Tuple, Optional, AsyncGenerator, Callable
from uuid import UUID
import asyncio
import json
import logging
from datetime import datetime

from app.agents.base_agent import BaseAgent
from app.core.interfaces.agent_interface import AgentContext, AgentResult
from app.core.interfaces.llm_interface import ILLMClient
from app.core.interfaces.tool_interface import ITool
from app.core.interfaces.repo_interface import IAnomalyRepo, IAgentLogRepo, IFeatureRepo, ITransactionRepo, ITenantConfigRepo, IContractRepo
from app.agents.fact_rag_agent import FactRAGAgent
from app.agents.solver_rag_agent import SolverRAGAgent
from app.services.confidence_engine import ConfidenceEngine
from app.core.exceptions import ProcessingError, NotFoundError

logger = logging.getLogger(__name__)

class InvestigatorAgent(BaseAgent):
    def __init__(
        self,
        llm: ILLMClient,
        rule_tool: ITool,
        stat_tool: ITool,
        duplicate_tool: ITool,
        ml_tool: ITool,
        ae_tool: ITool,
        lstm_tool: ITool,
        prophet_trend: ITool,
        kmeans_peer: ITool,
        fact_rag: FactRAGAgent,
        solver_rag: SolverRAGAgent,
        confidence_engine: Optional[ConfidenceEngine],
        txn_repo: ITransactionRepo,
        feature_repo: IFeatureRepo,
        anomaly_repo: IAnomalyRepo,
        agent_log_repo: IAgentLogRepo,
        config_repo: ITenantConfigRepo,
        contract_repo: Optional[IContractRepo] = None
    ):
        self._llm = llm
        self._rule_tool = rule_tool
        self._stat_tool = stat_tool
        self._duplicate_tool = duplicate_tool
        self._ml_tool = ml_tool
        self._ae_tool = ae_tool
        self._lstm_tool = lstm_tool
        self._prophet_trend = prophet_trend
        self._kmeans_peer = kmeans_peer
        self._fact_rag = fact_rag
        self._solver_rag = solver_rag
        self._confidence_engine = confidence_engine
        self._txn_repo = txn_repo
        self._feature_repo = feature_repo
        self._anomaly_repo = anomaly_repo
        self._agent_log_repo = agent_log_repo
        self._config_repo = config_repo
        self._contract_repo = contract_repo

    @property
    def name(self) -> str:
        return "InvestigatorAgent"

    async def stream_run(self, context: AgentContext) -> AsyncGenerator[Dict[str, Any], None]:
        if not context.transaction_id:
            yield {"type": "error", "content": "transaction_id is required"}
            return

        try:
            msg = "Gathering multi-model evidence and tenant context..."
            yield {"step_type": "thought", "content": msg}
            await self._log_step(context.transaction_id, "thought", msg)

            config = await self._config_repo.get_by_tenant(context.tenant_id)
            if not config:
                config = {
                    "materiality_threshold": 500.0,
                    "rule_weight": 0.20, "stat_weight": 0.10, "if_weight": 0.10, 
                    "ae_weight": 0.10, "lstm_weight": 0.10, "prophet_weight": 0.10,
                    "kmeans_weight": 0.15, "duplicate_weight": 0.15,
                    "high_score_min": 70, "medium_score_min": 40
                }

            # Parallelize data gathering
            txn_task = self._txn_repo.get_by_id(context.transaction_id)
            feat_task = self._feature_repo.get_by_transaction_id(context.transaction_id)

            txn, feat_model = await asyncio.gather(txn_task, feat_task)

            if not txn: raise NotFoundError(f"Transaction {context.transaction_id} not found")

            # Fetch history
            history = await self._fetch_history_series(txn.user_id, context.tenant_id, txn.date)
            
            # GAP-7: Try to fetch contract metadata for compliance context
            compliance_context = {}
            if self._contract_repo:
                # Simple lookup by vendor_id for latest contract
                from sqlalchemy import select, desc
                from app.domain.models.contract import Contract
                res = await getattr(self._contract_repo, "_session").execute(
                    select(Contract).where(Contract.vendor_id == txn.vendor_id).order_by(desc(Contract.created_at)).limit(1)
                )
                contract = res.scalar_one_or_none()
                if contract and contract.metadata_json:
                    compliance_context = contract.metadata_json

            # 1. Prepare Features
            features = {
                "transaction_id": txn.id,
                "amount": float(txn.amount),
                "date": txn.date,
                "user_id": txn.user_id,
                "vendor_id": txn.vendor_id,
                "transaction_type": txn.transaction_type,
                "tenant_id": txn.tenant_id,
                "user_avg_amount": float(getattr(feat_model, "user_avg_amount", 0.0) or 0.0),
                "amount_vs_user_avg": float(getattr(feat_model, "amount_vs_user_avg", 1.0) or 1.0),
                "z_score": float(getattr(feat_model, "z_score", 0.0) or 0.0),
                "deviation_ratio": float(getattr(feat_model, "deviation_ratio", 0.0) or 0.0),
                "txn_count_last_24h": int(getattr(feat_model, "txn_count_last_24h", 0) or 0),
                "is_weekend": bool(getattr(feat_model, "is_weekend", False)),
                "data_quality": "High" if len(history) >= 10 else "Insufficient historical data",
                "pre_fetched_history": history,
                "pre_fetched_history_prophet": history,
                "compliance_context": compliance_context
            }

            # 2. Action: Parallel Execute Tools
            tools = [
                self._rule_tool, self._stat_tool, self._duplicate_tool,
                self._ml_tool, self._ae_tool, self._lstm_tool, 
                self._prophet_trend, self._kmeans_peer
            ]
            tasks = [tool.run(features) for tool in tools]
            results_list = await asyncio.gather(*tasks)
            
            tool_results = {tool.name: res for tool, res in zip(tools, results_list)}
            await self._log_step(context.transaction_id, "observation", f"Multi-model verification: {len(tool_results)} tools reported.")
            
            # 3. Thought: Reasoning over findings
            hybrid_score, risk_level = self._compute_hybrid_score(tool_results, config)
            
            # 4. Materiality Logic
            is_flagged = risk_level in ("Medium", "High")
            materiality_threshold = float(config.get("materiality_threshold", 500))
            if float(txn.amount) < materiality_threshold:
                is_flagged = False
                risk_level = "Low"

            # 5. Dual RAG: Fetch Evidence & Remediation for Flagged Items
            evidence_refs = []
            remediation_text = None
            if is_flagged:
                msg = "Performing Dual RAG lookup (Contracts + Playbooks)..."
                yield {"step_type": "thought", "content": msg}
                await self._log_step(context.transaction_id, "thought", msg)
                
                query = f"Billing terms and limits for vendor {txn.vendor_id} or transaction type {txn.transaction_type}"
                evidence_refs = await self._fact_rag.get_evidence(context.tenant_id, query)
                
                anomaly_desc = f"{risk_level} risk anomaly detected. Hybrid Score: {hybrid_score}. Amount: {txn.amount}. Tools triggered: {[t for t,r in tool_results.items() if r.is_anomaly]}"
                playbook = await self._solver_rag.get_remediation(context.tenant_id, anomaly_desc)
                if playbook:
                    steps_formatted = "\n".join([f"{i+1}. {s}" for i, s in enumerate(playbook['steps'])])
                    remediation_text = f"**Recommended Action Plan ({playbook['type']}):**\n{steps_formatted}"

            # 6. FAST PATH: Skip LLM for Low-Risk transactions
            if risk_level == "Low":
                narrative = "Analysis complete. Transaction parameters reflect baseline behavior. No immediate risk triggers identified across multi-model suite."
            else:
                msg = f"Generating detailed reasoning for {risk_level} risk..."
                yield {"step_type": "thought", "content": msg}
                await self._log_step(context.transaction_id, "thought", msg)
                narrative = await self._generate_grounded_reasoning(txn, features, tool_results, hybrid_score, risk_level, evidence_refs)
            
            # 7. Persist with Enhanced Metadata
            await self._persist_enhanced_anomaly(
                context.transaction_id, context.tenant_id, 
                hybrid_score, risk_level, narrative, 
                tool_results, is_flagged, features, 
                evidence_refs, remediation_text
            )
            
            await self._log_step(context.transaction_id, "complete", narrative)

            yield {
                "type": "complete",
                "output": {
                    "transaction_id": str(context.transaction_id),
                    "hybrid_score": hybrid_score,
                    "risk_level": risk_level,
                    "narrative": narrative,
                    "is_flagged": is_flagged,
                    "confidence_warning": "Low data availability" if len(history) < 10 else None
                }
            }

        except Exception as e:
            logger.error(f"InvestigatorAgent error: {str(e)}")
            yield {"type": "error", "content": str(e)}

    async def _generate_grounded_reasoning(self, txn, features, tool_results, hybrid_score, risk_level, evidence_refs) -> str:
        system_prompt = """You are a financial risk analyst. Explain why a transaction is flagged using ONLY the provided structured data and contract evidence.

OUTPUT FORMAT (strictly follow this style):
- Transaction amount ($AMOUNT) is [higher/lower] than average ($AVG).
- High/Low Z-score ($Z) indicates it is a [strong/weak] outlier.
- [One sentence about trend/seasonality/frequency spikes/duplicates].
- [One sentence about peer group behavior from K-Means].
- [One sentence linking to contract evidence or compliance flags].
- [Summary of risk score and tool agreement].

Keep it extremely brief."""

        ml_score = max(tool_results[t].score for t in ["isolation_forest", "autoencoder", "lstm_forecaster", "prophet_trend", "kmeans_peer"])
        
        evidence_str = "None"
        if evidence_refs:
            evidence_str = "; ".join([f"{e['title']}: {e['text'][:100]}..." for e in evidence_refs])

        user_prompt = f"""INPUT:
- Amount: ${txn.amount:,.2f}
- User Avg Amount: ${features['user_avg_amount']:,.2f}
- Z-score: {features['z_score']:.2f}
- Rule Flags: {", ".join(tool_results['rule_engine'].raw_output.get('flags', []))}
- Duplicate Found: {tool_results['duplicate_detector'].is_anomaly}
- Risk Score: {hybrid_score:.2f}
- Contract Evidence: {evidence_str}
"""
        return await self._llm.complete(system_prompt, user_prompt)

    async def _persist_enhanced_anomaly(
        self, txn_id: UUID, tenant_id: UUID, 
        hybrid_score: float, risk_level: str, narrative: str, 
        tool_results: Dict[str, Any], is_flagged: bool, features: Dict[str, Any], 
        evidence_refs: List[Dict[str, Any]], remediation: Optional[str]
    ):
        # Use Weighted Confidence Engine if available
        if self._confidence_engine:
            conf_result = await self._confidence_engine.calculate_confidence(
                tenant_id=tenant_id,
                tool_results=tool_results,
                risk_level=risk_level,
                evidence_refs=evidence_refs,
                history_len=len(features["pre_fetched_history"])
            )
            confidence = conf_result["score"]
            breakdown = conf_result["breakdown"]
        else:
            confidence = 0.9
            breakdown = {}

        ml_tools = ["isolation_forest", "autoencoder", "lstm_forecaster", "prophet_trend", "kmeans_peer"]
        primary = [t.replace('_', ' ').title() for t, r in tool_results.items() if r.score >= 0.5]
        supporting = [t.replace('_', ' ').title() for t, r in tool_results.items() if 0.2 < r.score < 0.5]

        max_ml = max(tool_results[t].score for t in ml_tools)

        anomaly_data = {
            "transaction_id": txn_id,
            "rule_score": round(tool_results["rule_engine"].score * 100, 2),
            "stat_score": round(tool_results["statistical_engine"].score * 100, 2),
            "ml_score": round(max_ml * 100, 2),
            "hybrid_score": hybrid_score,
            "risk_level": risk_level,
            "agent_narrative": narrative,
            "confidence": confidence,
            "confidence_breakdown": breakdown,
            "tools_used": {
                "primary": primary,
                "supporting": supporting,
                "data_quality": features["data_quality"]
            },
            "is_flagged": is_flagged,
            "evidence_refs": evidence_refs,
            "remediation": remediation
        }
        await self._anomaly_repo.upsert(anomaly_data)

    async def _log_step(self, txn_id: UUID, step_type: str, content: str):
        from app.infrastructure.database.session import AsyncSessionLocal
        async with AsyncSessionLocal() as log_db:
            try:
                from app.infrastructure.database.repositories.agent_log_repo import PostgresAgentLogRepo
                repo = PostgresAgentLogRepo(log_db)
                log_data = {"transaction_id": txn_id, "agent_name": self.name, "step_type": step_type, "content": content}
                await repo.append_log(log_data)
                await log_db.commit()
            except Exception as e:
                logger.error(f"Failed to persist live log: {e}")

    def _compute_hybrid_score(self, tool_results: Dict[str, Any], config: Dict[str, Any]) -> Tuple[float, str]:
        weights = {
            "rule": float(config.get("rule_weight", 0.20)),
            "stat": float(config.get("stat_weight", 0.10)),
            "if": float(config.get("if_weight", 0.10)),
            "ae": float(config.get("ae_weight", 0.10)),
            "lstm": float(config.get("lstm_weight", 0.10)),
            "prophet": float(config.get("prophet_weight", 0.10)),
            "kmeans": float(config.get("kmeans_weight", 0.15)),
            "duplicate_detector": float(config.get("duplicate_weight", 0.15))
        }
        
        scores = {k: tool_results[k].score for k in weights if k in tool_results}

        # Apply Power Scaling
        for k in scores:
            scores[k] = scores[k] ** 1.5
            
        total_w = sum(weights.values())
        if total_w > 0:
            for k in weights: weights[k] /= total_w

        hybrid_raw = sum(weights.get(k, 0) * scores.get(k, 0) for k in scores) * 100
        
        if hybrid_raw > 0:
            if hybrid_raw < 30: hybrid = hybrid_raw * 0.8
            elif hybrid_raw > 70: hybrid = min(100, hybrid_raw * 1.2)
            else: hybrid = hybrid_raw
        else:
            hybrid = 0.0

        h_min = config.get("high_score_min", 70)
        m_min = config.get("medium_score_min", 40)

        if hybrid >= h_min: risk_level = "High"
        elif hybrid >= m_min: risk_level = "Medium"
        else: risk_level = "Low"

        return round(hybrid, 2), risk_level

    async def _fetch_history_series(self, user_id: str, tenant_id: UUID, current_txn_date: datetime) -> List[Dict[str, Any]]:
        from app.domain.models.transaction import Transaction
        from app.domain.models.feature import Feature
        from sqlalchemy import select, desc
        
        db = getattr(self._txn_repo, "session", None) or getattr(self._txn_repo, "_db", None)
        if db is None:
            return []

        query = (
            select(Transaction.date, Transaction.amount, Feature.day_of_week, Feature.txn_count_last_24h)
            .join(Feature, Transaction.id == Feature.transaction_id)
            .where(Transaction.user_id == user_id)
            .where(Transaction.tenant_id == tenant_id)
            .where(Transaction.date < current_txn_date)
            .order_by(desc(Transaction.date))
            .limit(30)
        )
        result = await db.execute(query)
        rows = result.all()
        return [{"date": r[0], "amount": float(r[1]), "day_of_week": r[2], "txn_count_last_24h": r[3] or 0} for r in reversed(rows)]
