from celery import Celery
from celery.schedules import crontab
from app.config import settings
import asyncio
from uuid import UUID
import logging

logger = logging.getLogger(__name__)

celery_app = Celery(
    "finance_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND
)

celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    worker_concurrency=1,
)

@celery_app.task(bind=True, max_retries=3)
def run_full_pipeline_task(self, tenant_id_str: str):
    from app.infrastructure.database.session import AsyncSessionLocal
    from app.infrastructure.database.repositories.transaction_repo import PostgresTransactionRepo
    from app.infrastructure.database.repositories.feature_repo import PostgresFeatureRepo
    from app.infrastructure.database.repositories.anomaly_repo import PostgresAnomalyRepo
    from app.infrastructure.database.repositories.agent_log_repo import PostgresAgentLogRepo
    from app.infrastructure.database.repositories.tenant_config_repo import PostgresTenantConfigRepo
    from app.infrastructure.database.repositories.contract_repo import PostgresContractRepo
    from app.infrastructure.database.repositories.playbook_repo import PostgresPlaybookRepo
    from app.api.dependencies import (
        get_llm_client, get_rule_engine, get_statistical_engine, 
        get_isolation_forest, get_autoencoder, get_lstm_forecaster,
        get_prophet_trend, get_kmeans_peer, get_embedding_service
    )
    from app.agents.investigator_agent import InvestigatorAgent
    from app.agents.fact_rag_agent import FactRAGAgent
    from app.agents.solver_rag_agent import SolverRAGAgent
    from app.services.feature_pipeline import FeaturePipeline
    from app.services.confidence_engine import ConfidenceEngine
    
    tenant_id = UUID(tenant_id_str)

    def _safe_update(progress: int, message: str):
        try:
            self.update_state(state='PROGRESS', meta={'progress': progress, 'message': message})
        except Exception as update_exc:
            logger.warning(f"Progress update skipped: {update_exc}")
    
    async def _run():
        # 1. Step A: Identification
        logger.info(f"Pipeline [Tenant {tenant_id}]: Identifying unanalyzed transactions")
        _safe_update(5, 'Identifying transactions...')
        async with AsyncSessionLocal() as db:
            txn_repo = PostgresTransactionRepo(db)
            target_ids = await txn_repo.get_unanalyzed_ids(tenant_id)
            total = len(target_ids)
            
        if total == 0:
            logger.info(f"Pipeline [Tenant {tenant_id}]: No new transactions found")
            _safe_update(100, 'All transactions already analyzed.')
            return {"analyzed": 0}

        # 2. Step B: Feature Computation (Independent Transaction)
        logger.info(f"Pipeline [Tenant {tenant_id}]: Computing features for {total} transactions")
        _safe_update(10, f'Computing features for {total} txns...')
        
        async with AsyncSessionLocal() as db:
            txn_repo = PostgresTransactionRepo(db)
            feature_repo = PostgresFeatureRepo(db)
            pipeline = FeaturePipeline(txn_repo, feature_repo)
            
            async with db.begin():
                await pipeline.run(tenant_id, recompute_all=False, target_ids_override=target_ids)
            
            logger.info(f"Pipeline [Tenant {tenant_id}]: Feature phase complete")
            _safe_update(20, 'Features ready. Initializing tools...')

        # 3. Step C: Shared Resources Initialization
        llm = get_llm_client()
        rule_tool = get_rule_engine()
        stat_tool = get_statistical_engine()
        ml_tool = get_isolation_forest()
        ae_tool = get_autoencoder()
        lstm_tool = await get_lstm_forecaster()
        prophet_tool = get_prophet_trend()
        kmeans_tool = get_kmeans_peer()
        embed_service = get_embedding_service()
        
        # 4. Step D: Analysis Phase (Parallel Investigator Agents)
        logger.info(f"Pipeline [Tenant {tenant_id}]: Starting analysis for {total} transactions")
        max_concurrency = 10 
        semaphore = asyncio.Semaphore(max_concurrency)
        analyzed_count = 0
        failed_count = 0
        
        async def process_transaction(tid):
            nonlocal analyzed_count, failed_count
            async with semaphore:
                try:
                    async with AsyncSessionLocal() as agent_db:
                        # Repos for this isolated session
                        a_txn_repo = PostgresTransactionRepo(agent_db)
                        a_feat_repo = PostgresFeatureRepo(agent_db)
                        a_anomaly_repo = PostgresAnomalyRepo(agent_db)
                        a_log_repo = PostgresAgentLogRepo(agent_db)
                        a_config_repo = PostgresTenantConfigRepo(agent_db)
                        a_contract_repo = PostgresContractRepo(agent_db)
                        a_playbook_repo = PostgresPlaybookRepo(agent_db)
                        
                        # Services/Agents
                        fact_rag = FactRAGAgent(a_contract_repo, embed_service)
                        solver_rag = SolverRAGAgent(a_playbook_repo, embed_service)
                        conf_engine = ConfidenceEngine(agent_db)
                        
                        agent = InvestigatorAgent(
                            llm=llm, rule_tool=rule_tool, stat_tool=stat_tool,
                            duplicate_tool=duplicate_tool,
                            ml_tool=ml_tool, ae_tool=ae_tool, lstm_tool=lstm_tool,
                            prophet_trend=prophet_tool, kmeans_peer=kmeans_tool,
                            fact_rag=fact_rag, solver_rag=solver_rag,
                            confidence_engine=conf_engine,
                            txn_repo=a_txn_repo, feature_repo=a_feat_repo,
                            anomaly_repo=a_anomaly_repo, agent_log_repo=a_log_repo,
                            config_repo=a_config_repo,
                            contract_repo=a_contract_repo
                        )
                        
                        from app.core.interfaces.agent_interface import AgentContext
                        context = AgentContext(transaction_id=tid, tenant_id=tenant_id)
                        
                        async with agent_db.begin():
                            await agent.run(context)
                            
                except Exception as exc:
                    failed_count += 1
                    logger.error(f"Transaction {tid} failed: {str(exc)}")
                    return False
                else:
                    analyzed_count += 1
                    if analyzed_count % 5 == 0 or analyzed_count == total:
                        progress = 20 + int((analyzed_count / total * 80))
                        _safe_update(progress, f'Progress: {analyzed_count}/{total} analyzed ({failed_count} failed)')
                    return True

        await asyncio.gather(*(process_transaction(tid) for tid in target_ids))
        logger.info(f"Pipeline [Tenant {tenant_id}]: Done. Total={total}, Failed={failed_count}")

        return {"analyzed": analyzed_count, "failed": failed_count}

    # Execute async loop
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
    try:
        return loop.run_until_complete(_run())
    except Exception as exc:
        logger.exception(f"Pipeline task failed: {str(exc)}")
        raise

# GAP-07: Configure Celery Beat scheduled tasks
celery_app.conf.beat_schedule = {
    'nightly-full-analysis': {
        'task': 'app.worker.run_full_pipeline_task',
        'schedule': crontab(hour=2, minute=0),
        'args': ("00000000-0000-0000-0000-000000000000",)
    },
}
