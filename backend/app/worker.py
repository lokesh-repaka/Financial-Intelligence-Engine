import sys
import os
from celery import Celery
from celery.schedules import crontab
from app.config import settings
import asyncio
from uuid import UUID
import logging

# Ensure the backend directory is in the path
# This allows 'import ml_training' to work regardless of where the worker is started
sys.path.insert(0, os.path.realpath(os.path.join(os.path.dirname(__file__), "..")))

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
    from app.api.dependencies import get_llm_client, get_rule_engine, get_statistical_engine, get_isolation_forest, get_autoencoder, get_lstm_forecaster
    from app.agents.investigator_agent import InvestigatorAgent
    from app.services.feature_pipeline import FeaturePipeline
    from app.services.data_validation_service import DataValidationService
    from app.services.model_readiness_service import ModelReadinessService
    
    tenant_id = UUID(tenant_id_str)

    def _safe_update(progress: int, message: str):
        try:
            self.update_state(state='PROGRESS', meta={'progress': progress, 'message': message})
        except Exception as update_exc:
            logger.warning(f"Progress update skipped: {update_exc}")
    
    async def _run():
        # 1. Step A: Identification
        logger.info(f"Pipeline [Tenant {tenant_id}]: Identifying unanalyzed transactions")
        _safe_update(2, 'Identifying transactions...')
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
        _safe_update(5, f'Computing features for {total} txns...')
        
        async with AsyncSessionLocal() as db:
            txn_repo = PostgresTransactionRepo(db)
            feature_repo = PostgresFeatureRepo(db)
            pipeline = FeaturePipeline(txn_repo, feature_repo)
            
            async with db.begin():
                await pipeline.run(tenant_id, recompute_all=False, target_ids_override=target_ids)
            await db.commit() # Ensure changes are committed before readiness check
            
            logger.info(f"Pipeline [Tenant {tenant_id}]: Feature phase complete")
            _safe_update(10, 'Features ready. Checking model readiness...')

        # 3. NEW Step: Model Readiness
        async with AsyncSessionLocal() as db:
            txn_repo = PostgresTransactionRepo(db)
            feature_repo = PostgresFeatureRepo(db)
            readiness_service = ModelReadinessService(feature_repo, txn_repo)
            
            _safe_update(12, 'Validating ML models (this may trigger training)...')
            logger.info(f"Pipeline [Tenant {tenant_id}]: Starting model readiness check")
            model_paths = await readiness_service.ensure_all_models_ready(tenant_id)
            logger.info(f"Pipeline [Tenant {tenant_id}]: Models ready - {model_paths.summary()}")
            _safe_update(20, 'Models ready. Initializing tools...')

        # 4. Step C: Tool Initialization
        llm = get_llm_client()
        rule_tool = get_rule_engine()
        stat_tool = get_statistical_engine()
        ml_tool = get_isolation_forest()
        ae_tool = get_autoencoder()
        lstm_tool = await get_lstm_forecaster()
        validation_service = DataValidationService(project_root="backend")
        
        # Configure tools with checked paths
        if model_paths.has_isolation_forest():
            ml_tool.set_model_path(model_paths.isolation_forest)
        if model_paths.has_autoencoder():
            ae_tool.set_model_path(model_paths.autoencoder)
        if model_paths.has_lstm():
            lstm_tool.set_model_path(model_paths.lstm)

        # 5. Step D: Analysis Phase (Parallel Investigator Agents)
        logger.info(f"Pipeline [Tenant {tenant_id}]: Starting analysis for {total} transactions")
        max_concurrency = 15
        semaphore = asyncio.Semaphore(max_concurrency)
        analyzed_count = 0
        failed_count = 0
        
        async def process_transaction(tid):
            nonlocal analyzed_count, failed_count
            async with semaphore:
                try:
                    async with AsyncSessionLocal() as agent_db:
                        a_txn_repo = PostgresTransactionRepo(agent_db)
                        a_feat_repo = PostgresFeatureRepo(agent_db)
                        a_anomaly_repo = PostgresAnomalyRepo(agent_db)
                        a_log_repo = PostgresAgentLogRepo(agent_db)
                        a_config_repo = PostgresTenantConfigRepo(agent_db)
                        
                        agent = InvestigatorAgent(
                            llm=llm, rule_tool=rule_tool, stat_tool=stat_tool,
                            ml_tool=ml_tool, ae_tool=ae_tool, lstm_tool=lstm_tool,
                            txn_repo=a_txn_repo, feature_repo=a_feat_repo,
                            anomaly_repo=a_anomaly_repo, agent_log_repo=a_log_repo,
                            config_repo=a_config_repo, validation_service=validation_service,
                            model_paths=model_paths # Pass model paths to agent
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
                    if analyzed_count % 10 == 0 or analyzed_count == total:
                        progress = 20 + int((analyzed_count / total * 80))
                        _safe_update(progress, f'Progress: {analyzed_count}/{total} analyzed ({failed_count} failed)')
                    return True

        await asyncio.gather(*(process_transaction(tid) for tid in target_ids))
        logger.info(f"Pipeline [Tenant {tenant_id}]: Done. Total={total}, Failed={failed_count}")

        return {"analyzed": analyzed_count, "failed": failed_count, "models": model_paths.summary()}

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

@celery_app.task
def run_weekly_drift_monitoring_task():
    """
    Periodic task to check for data/prediction drift.
    """
    from app.infrastructure.database.session import AsyncSessionLocal
    from app.infrastructure.database.repositories.transaction_repo import PostgresTransactionRepo
    from app.infrastructure.database.repositories.feature_repo import PostgresFeatureRepo
    from app.infrastructure.database.repositories.anomaly_repo import PostgresAnomalyRepo
    from app.services.drift_monitoring_service import DriftMonitoringService
    from sqlalchemy import text
    
    async def _run():
        async with AsyncSessionLocal() as db:
            # 1. Get all active tenants
            result = await db.execute(text("SELECT id FROM tenants"))
            tenants = [row[0] for row in result.all()]
            
            # 2. Run drift report for each
            txn_repo = PostgresTransactionRepo(db)
            feat_repo = PostgresFeatureRepo(db)
            anomaly_repo = PostgresAnomalyRepo(db)
            service = DriftMonitoringService(db, txn_repo, feat_repo, anomaly_repo)
            
            for tid in tenants:
                logger.info(f"Running drift monitor for tenant {tid}")
                report = await service.run_drift_report(tid)
                if report.overall_drift_detected:
                    logger.warning(f"DRIFT DETECTED for tenant {tid}: {report.drifted_features}")
                    # Future: Send actual Slack alert here
                    
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
    loop.run_until_complete(_run())

@celery_app.task(bind=True)
def train_all_models_task(self, incremental: bool = False, model_type: str = "all", tenant_id_str: str = None):
    """
    Triggers retraining for ML models.
    model_type: 'all', 'isolation_forest', 'autoencoder', 'lstm'
    """
    from ml_training.train_isolation_forest import train_model as train_if
    from ml_training.train_autoencoder import train_model as train_ae
    from ml_training.train_lstm import train_model as train_lstm
    
    tenant_id = UUID(tenant_id_str) if tenant_id_str else None
    tenant_label = tenant_id_str if tenant_id_str else "foundation"

    def _safe_update(progress: int, message: str):
        try:
            self.update_state(state='PROGRESS', meta={'progress': progress, 'message': message})
        except:
            pass

    try:
        models_to_train = []
        if model_type == "all":
            models_to_train = ["if", "ae", "lstm"]
        else:
            models_to_train = [model_type]

        if "if" in models_to_train or "isolation_forest" in models_to_train:
            _safe_update(10, f"[{tenant_label}] Starting Isolation Forest training...")
            train_if(tenant_id=tenant_id)
        
        if "ae" in models_to_train or "autoencoder" in models_to_train:
            _safe_update(40, f"[{tenant_label}] Starting Autoencoder {'incremental ' if incremental else ''}training...")
            train_ae(incremental=incremental, tenant_id=tenant_id)
        
        if "lstm" in models_to_train:
            _safe_update(70, f"[{tenant_label}] Starting LSTM {'incremental ' if incremental else ''}training...")
            train_lstm(incremental=incremental, tenant_id=tenant_id)
        
        _safe_update(100, f"[{tenant_label}] Retraining completed successfully.")
        return {"status": "success", "tenant_id": tenant_id_str, "incremental": incremental, "models": models_to_train}
    except Exception as e:
        logger.exception(f"Retraining failed for {tenant_label}: {str(e)}")
        raise

@celery_app.task
def evaluate_retraining_triggers(tenant_id_str: str = None):
    """
    Evaluates if retraining should be triggered based on:
    1. Transaction count since last run.
    2. Model drift scores.
    3. Manual/Schedule overrides.
    """
    from app.infrastructure.database.session import AsyncSessionLocal
    from app.infrastructure.database.repositories.transaction_repo import PostgresTransactionRepo
    from app.infrastructure.database.repositories.feature_repo import PostgresFeatureRepo
    from app.infrastructure.database.repositories.anomaly_repo import PostgresAnomalyRepo
    from app.services.drift_monitoring_service import DriftMonitoringService
    from sqlalchemy import text
    import mlflow
    from datetime import datetime
    
    mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
    client = mlflow.tracking.MlflowClient()
    
    async def _run():
        async with AsyncSessionLocal() as db:
            # 1. Get tenants to check
            if tenant_id_str:
                tenants = [UUID(tenant_id_str)]
            else:
                result = await db.execute(text("SELECT id FROM tenants"))
                tenants = [row[0] for row in result.all()]
            
            txn_repo = PostgresTransactionRepo(db)
            feat_repo = PostgresFeatureRepo(db)
            anomaly_repo = PostgresAnomalyRepo(db)
            drift_service = DriftMonitoringService(db, txn_repo, feat_repo, anomaly_repo)
            
            for tid in tenants:
                trigger_reason = None
                
                # --- CHECK 1: TRANSACTION THRESHOLD ---
                experiment = client.get_experiment_by_name(settings.MLFLOW_EXPERIMENT_NAME)
                last_date = datetime(2000, 1, 1)
                if experiment:
                    runs = client.search_runs(
                        experiment_ids=[experiment.experiment_id],
                        order_by=["start_time DESC"],
                        max_results=1
                    )
                    if runs:
                        last_date = datetime.fromtimestamp(runs[0].info.start_time / 1000.0)
                
                new_count = await txn_repo.count_since(tid, last_date)
                if new_count >= settings.RETRAINING_THRESHOLD:
                    trigger_reason = f"Threshold met: {new_count} new transactions"

                # --- CHECK 2: DATA DRIFT ---
                if not trigger_reason:
                    report = await drift_service.run_drift_report(tid)
                    if report.overall_drift_detected or report.prediction_drift_score > 0.35:
                        trigger_reason = f"Drift detected: Prediction score {report.prediction_drift_score}"

                if trigger_reason:
                    logger.info(f"Retraining triggered for tenant {tid}: {trigger_reason}")
                    # Trigger retraining task for THIS tenant
                    train_all_models_task.delay(tenant_id_str=str(tid), incremental=True)

    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
    loop.run_until_complete(_run())

# GAP-07: Configure Celery Beat scheduled tasks
celery_app.conf.beat_schedule = {
    'nightly-full-analysis': {
        'task': 'app.worker.run_full_pipeline_task',
        'schedule': crontab(hour=2, minute=0),
        'args': ("00000000-0000-0000-0000-000000000000",) # System default tenant
    },
    'weekly-drift-monitoring': {
        'task': 'app.worker.run_weekly_drift_monitoring_task',
        'schedule': crontab(day_of_week=1, hour=6, minute=0), # Monday 6 AM
    },
    'hourly-retraining-check': {
        'task': 'app.worker.evaluate_retraining_triggers',
        'schedule': crontab(minute=0), # Every hour
    }
}






