from typing import List, Dict, Any, Tuple, Optional, AsyncGenerator, Callable
from uuid import UUID
import asyncio
import json
import logging
import pandas as pd
from datetime import datetime

from app.agents.base_agent import BaseAgent
from app.core.interfaces.agent_interface import AgentContext, AgentResult
from app.core.interfaces.llm_interface import ILLMClient
from app.core.interfaces.tool_interface import ITool, ToolResult
from app.core.interfaces.repo_interface import IAnomalyRepo, IAgentLogRepo, IFeatureRepo, ITransactionRepo, ITenantConfigRepo
from app.core.exceptions import ProcessingError, NotFoundError
from app.services.data_validation_service import DataValidationService
from app.services.model_readiness_service import ModelPaths
from app.core.ml.constants import FEATURE_COLUMNS

logger = logging.getLogger(__name__)

class InvestigatorAgent(BaseAgent):
    def __init__(
        self,
        llm: ILLMClient,
        rule_tool: ITool,
        stat_tool: ITool,
        ml_tool: ITool,
        ae_tool: ITool,
        lstm_tool: ITool,
        txn_repo: ITransactionRepo,
        feature_repo: IFeatureRepo,
        anomaly_repo: IAnomalyRepo,
        agent_log_repo: IAgentLogRepo,
        config_repo: ITenantConfigRepo,
        validation_service: DataValidationService,
        model_paths: Optional[ModelPaths] = None,
    ):
        self._llm = llm
        self._rule_tool = rule_tool
        self._stat_tool = stat_tool
        self._ml_tool = ml_tool
        self._ae_tool = ae_tool
        self._lstm_tool = lstm_tool
        self._txn_repo = txn_repo
        self._feature_repo = feature_repo
        self._anomaly_repo = anomaly_repo
        self._agent_log_repo = agent_log_repo
        self._config_repo = config_repo
        self._validation_service = validation_service
        self._model_paths = model_paths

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
                    "rule_weight": 0.3, "stat_weight": 0.15, "if_weight": 0.15, "ae_weight": 0.2, "lstm_weight": 0.2,
                    "high_score_min": 70, "medium_score_min": 40
                }

            # Parallelize data gathering
            txn_task = self._txn_repo.get_by_id(context.transaction_id)
            feat_task = self._feature_repo.get_by_transaction_id(context.transaction_id)

            txn, feat_model = await asyncio.gather(txn_task, feat_task)

            if not txn: raise NotFoundError(f"Transaction {context.transaction_id} not found")

            history = await self._fetch_lstm_history(
                user_id=txn.user_id,
                tenant_id=context.tenant_id,
                current_txn_date=txn.date,
            )
            
            # 1. Handle "Undefined" Prevention
            features = {
                "amount": float(txn.amount),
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
                "data_quality": "High" if feat_model else "Insufficient historical data",
                "pre_fetched_history": history, # Injected for LSTM tool
                "context": context # Injected for per-tenant model loading
            }

            # --- DATA VALIDATION (F22) ---
            feat_df = pd.DataFrame([{col: features.get(col, 0) for col in FEATURE_COLUMNS}])
            val_result = self._validation_service.validate_inference_data(feat_df)
            
            if val_result.severity == "critical":
                error_msg = f"Critical data validation failure: {val_result.failures[0]}"
                yield {"step_type": "thought", "content": f"ABORTING: {error_msg}"}
                await self._log_step(context.transaction_id, "error", error_msg)
                raise ProcessingError(error_msg)

            # 2. Action: Parallel Execute Tools
            # Configure tools with checked paths if available
            if self._model_paths:
                if self._model_paths.has_isolation_forest():
                    self._ml_tool.set_model_path(self._model_paths.isolation_forest)
                if self._model_paths.has_autoencoder():
                    self._ae_tool.set_model_path(self._model_paths.autoencoder)
                if self._model_paths.has_lstm():
                    self._lstm_tool.set_model_path(self._model_paths.lstm)

            tools = [self._rule_tool, self._stat_tool, self._ml_tool, self._ae_tool, self._lstm_tool]
            
            # Execute tools, but handle unavailable models
            async def run_tool(tool):
                # If model is unavailable and it's an ML tool, return neutral result
                if self._model_paths:
                    if tool.name == "isolation_forest" and not self._model_paths.has_isolation_forest():
                        return ToolResult(score=0.5, is_anomaly=False, raw_output={"status": "model_unavailable"}, confidence=0.0)
                    if tool.name == "autoencoder" and not self._model_paths.has_autoencoder():
                        return ToolResult(score=0.5, is_anomaly=False, raw_output={"status": "model_unavailable"}, confidence=0.0)
                    if tool.name == "lstm_forecaster" and not self._model_paths.has_lstm():
                        return ToolResult(score=0.5, is_anomaly=False, raw_output={"status": "model_unavailable"}, confidence=0.0)
                
                return await tool.run(features)

            tasks = [run_tool(tool) for tool in tools]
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

            # 5. FAST PATH: Skip LLM for Low-Risk transactions
            if risk_level == "Low":
                narrative = "Analysis complete. Transaction parameters reflect baseline behavior. No immediate risk triggers identified across multi-model suite."
            else:
                # Only use LLM for concerning items
                msg = f"Generating detailed reasoning for {risk_level} risk..."
                yield {"step_type": "thought", "content": msg}
                await self._log_step(context.transaction_id, "thought", msg)
                narrative = await self._generate_grounded_reasoning(txn, features, tool_results, hybrid_score, risk_level)
            
            # 6. Persist with Enhanced Metadata
            await self._persist_enhanced_anomaly(context.transaction_id, hybrid_score, risk_level, narrative, tool_results, is_flagged, features)
            
            # Only log the final completion/narrative to the DB to avoid parallel overhead
            await self._log_step(context.transaction_id, "complete", narrative)

            yield {
                "type": "complete",
                "output": {
                    "transaction_id": str(context.transaction_id),
                    "hybrid_score": hybrid_score,
                    "risk_level": risk_level,
                    "narrative": narrative,
                    "is_flagged": is_flagged,
                    "confidence_warning": "Low data availability" if features["data_quality"] != "High" else None
                }
            }

        except Exception as e:
            logger.error(f"InvestigatorAgent error: {str(e)}")
            yield {"type": "error", "content": str(e)}

    async def _generate_grounded_reasoning(self, txn, features, tool_results, hybrid_score, risk_level) -> str:
        system_prompt = """You are a financial risk analyst. Explain why a transaction is flagged using ONLY the provided structured data.

OUTPUT FORMAT (strictly follow this style, no labels like 'Summary' or 'Key Drivers'):
- Transaction amount ($AMOUNT) is [higher/lower] than average ($AVG).
- High/Low Z-score ($Z) indicates it is a [strong/weak] outlier.
- Large deviation ratio ($RATIO) shows [significant/minimal] behavioral deviation.
- [One sentence about weekend/transaction count if relevant].
- [Summary of why it's a high/low anomaly confidence including the risk score].

Keep it extremely brief. No conversational filler."""

        ml_score = max(tool_results['isolation_forest'].score, tool_results['autoencoder'].score, tool_results['lstm_forecaster'].score)
        
        user_prompt = f"""INPUT:
- Amount: ${txn.amount:,.2f}
- User Avg Amount: ${features['user_avg_amount']:,.2f}
- Z-score: {features['z_score']:.2f}
- Deviation Ratio: {features['deviation_ratio']:.2f}
- Is Weekend: {features['is_weekend']}
- Transaction Count (24h): {features['txn_count_last_24h']}
- Rule Score: {tool_results['rule_engine'].score:.2f}
- Statistical Score: {tool_results['statistical_engine'].score:.2f}
- ML Score: {ml_score:.2f}
- Risk Score: {hybrid_score:.2f}
"""
        return await self._llm.complete(system_prompt, user_prompt)

    async def _persist_enhanced_anomaly(self, txn_id: UUID, hybrid_score: float, risk_level: str, narrative: str, tool_results: Dict[str, Any], is_flagged: bool, features: Dict[str, Any]):
        # Calculate Advanced Confidence
        # 1. Base agreement between models
        ml_tools = ["isolation_forest", "autoencoder", "lstm_forecaster"]
        classic_tools = ["rule_engine", "statistical_engine"]
        
        if tool_results:
            ml_triggered = any(tool_results[t].score > 0.4 for t in ml_tools if t in tool_results)
            classic_triggered = any(tool_results[t].score > 0.4 for t in classic_tools if t in tool_results)
            
            # Agreement factor
            all_scores = [r.score for r in tool_results.values()]
            avg_score = sum(all_scores) / len(all_scores) if all_scores else 0
            
            # If only ML triggers, reduce confidence (black-box penalty)
            confidence_modifier = 1.0
            if ml_triggered and not classic_triggered:
                confidence_modifier = 0.7 
            
            # If data quality is low, reduce confidence
            if features["data_quality"] != "High":
                confidence_modifier *= 0.6

            # Final agreement count
            is_anomaly = risk_level in ("Medium", "High")
            agreement_count = sum(1 for r in tool_results.values() if r.is_anomaly == is_anomaly)
            base_confidence = agreement_count / len(tool_results)
            
            final_confidence = round(base_confidence * confidence_modifier, 2)

            # Categorize tools for frontend display
            primary = [t.replace('_', ' ').title() for t, r in tool_results.items() if r.score >= 0.5]
            supporting = [t.replace('_', ' ').title() for t, r in tool_results.items() if 0.2 < r.score < 0.5]
            
            rule_score = round(tool_results["rule_engine"].score * 100, 2)
            stat_score = round(tool_results["statistical_engine"].score * 100, 2)
            max_ml = max(tool_results["isolation_forest"].score, tool_results["autoencoder"].score, tool_results["lstm_forecaster"].score)
            ml_score = round(max_ml * 100, 2)
        else:
            final_confidence = 0.0
            primary = []
            supporting = []
            rule_score = 0.0
            stat_score = 0.0
            ml_score = 0.0

        anomaly_data = {
            "transaction_id": txn_id,
            "rule_score": rule_score,
            "stat_score": stat_score,
            "ml_score": ml_score,
            "hybrid_score": hybrid_score,
            "risk_level": risk_level,
            "agent_narrative": narrative,
            "confidence": float(final_confidence),
            "tools_used": {
                "primary": primary,
                "supporting": supporting,
                "data_quality": features["data_quality"]
            },
            "is_flagged": is_flagged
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

    def _compute_hybrid_score(self, tool_results: Dict[str, ToolResult], config: Dict[str, Any]) -> Tuple[float, str]:
        if not tool_results:
            return 0.0, "Low"
            
        # 1. Extract base Weights
        weights = {
            "rule": float(config.get("rule_weight", 0.3)),
            "stat": float(config.get("stat_weight", 0.15)),
            "if": float(config.get("if_weight", 0.15)),
            "ae": float(config.get("ae_weight", 0.2)),
            "lstm": float(config.get("lstm_weight", 0.2))
        }
        
        # 2. Extract Raw Scores (0.0 - 1.0)
        scores = {
            "rule": tool_results["rule_engine"].score,
            "stat": tool_results["statistical_engine"].score,
            "if": tool_results["isolation_forest"].score,
            "ae": tool_results["autoencoder"].score,
            "lstm": tool_results["lstm_forecaster"].score
        }

        # 3. Handle model availability
        if self._model_paths:
            if not self._model_paths.has_isolation_forest():
                weights["if"] = 0.0
            if not self._model_paths.has_autoencoder():
                weights["ae"] = 0.0
            if not self._model_paths.has_lstm():
                weights["lstm"] = 0.0

        # 4. Apply non-linear scaling
        # Use 1.5 power to spread scores but keep high values strong
        for k in scores:
            scores[k] = scores[k] ** 1.5
            
        # 5. Normalize weights
        total_w = sum(weights.values())
        if total_w > 0:
            for k in weights: weights[k] /= total_w
        else:
            return 0.0, "Low"

        # 6. Calculate Weighted Hybrid Score (0-100)
        hybrid_raw = sum(weights[k] * scores[k] for k in weights) * 100
        
        # 7. Risk Level Assignment
        h_min = config.get("high_score_min", 70)
        m_min = config.get("medium_score_min", 40)

        if hybrid_raw >= h_min: risk_level = "High"
        elif hybrid_raw >= m_min: risk_level = "Medium"
        else: risk_level = "Low"

        return round(hybrid_raw, 2), risk_level

    async def _fetch_lstm_history(self, user_id: str, tenant_id: UUID, current_txn_date: datetime) -> List[Dict[str, Any]]:
        from app.domain.models.transaction import Transaction
        from app.domain.models.feature import Feature
        from sqlalchemy import select, desc
        
        db = getattr(self._txn_repo, "session", None) or getattr(self._txn_repo, "_db", None)
        if db is None:
            logger.warning("Transaction repo has no accessible async session; returning empty LSTM history.")
            return []

        query = (
            select(Transaction.amount, Feature.day_of_week, Feature.txn_count_last_24h)
            .join(Feature, Transaction.id == Feature.transaction_id)
            .where(Transaction.user_id == user_id)
            .where(Transaction.tenant_id == tenant_id)
            .where(Transaction.date < current_txn_date)
            .order_by(desc(Transaction.date))
            .limit(30)
        )
        result = await db.execute(query)
        rows = result.all()
        return [{"amount": float(r[0]), "day_of_week": r[1], "txn_count_last_24h": r[2] or 0} for r in reversed(rows)]
