from typing import Optional
import logging
from fastapi import Depends, Request, HTTPException, status, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from jose import jwt, JWTError
from uuid import UUID
from app.config import settings
from app.infrastructure.database.session import get_db
from app.infrastructure.database.repositories.transaction_repo import PostgresTransactionRepo
from app.infrastructure.database.repositories.anomaly_repo import PostgresAnomalyRepo
from app.infrastructure.database.repositories.feature_repo import PostgresFeatureRepo
from app.infrastructure.database.repositories.agent_log_repo import PostgresAgentLogRepo
from app.infrastructure.database.repositories.tenant_repo import PostgresTenantRepo
from app.infrastructure.database.repositories.admin_repo import PostgresAdminRepo
from app.infrastructure.database.repositories.tenant_config_repo import PostgresTenantConfigRepo
from app.core.interfaces.repo_interface import ITransactionRepo, IAnomalyRepo, IFeatureRepo, IAgentLogRepo, ITenantRepo, ITenantConfigRepo, IAdminRepo
from app.core.auth_service import AuthService
from app.core.interfaces.llm_interface import ILLMClient
from app.infrastructure.llm.openai_client import OpenAIClient
from app.agents.ingestion_agent import IngestionAgent
from app.agents.investigator_agent import InvestigatorAgent
from app.agents.sql_copilot_agent import SQLCopilotAgent
from app.services.feature_pipeline import FeaturePipeline
from app.services.dashboard_service import DashboardService
from app.services.report_service import ReportService
from app.services.data_validation_service import DataValidationService
from app.services.preprocessing_service import PreprocessingService
from app.services.model_readiness_service import ModelReadinessService

def get_preprocessing_service() -> PreprocessingService:
    return PreprocessingService()
from app.services.drift_monitoring_service import DriftMonitoringService
from app.tools.data_tools.rule_engine import RuleEngineTool
from app.tools.data_tools.stat_engine import StatisticalEngineTool
from app.tools.ml_tools.isolation_forest import IsolationForestTool
from app.tools.ml_tools.autoencoder import AutoencoderTool
from app.tools.ml_tools.lstm_forecaster import LSTMForecasterTool
from app.core.security import ALGORITHM

logger = logging.getLogger(__name__)

reusable_oauth2 = HTTPBearer(auto_error=False)
_llm_client: Optional[ILLMClient] = None
_isolation_forest: Optional[IsolationForestTool] = None
_autoencoder: Optional[AutoencoderTool] = None
_lstm_forecaster: Optional[LSTMForecasterTool] = None

def get_llm_client() -> ILLMClient:
    global _llm_client
    if _llm_client is None:
        _llm_client = OpenAIClient(
            api_key=settings.OPENAI_API_KEY, 
            model=settings.LLM_MODEL,
            base_url=settings.LLM_BASE_URL
        )
    return _llm_client

async def get_tenant_repo(db: AsyncSession = Depends(get_db)) -> ITenantRepo:
    return PostgresTenantRepo(db)

async def get_admin_repo(db: AsyncSession = Depends(get_db)) -> IAdminRepo:
    return PostgresAdminRepo(db)

async def get_auth_service(
    admin_repo: IAdminRepo = Depends(get_admin_repo),
    tenant_repo: ITenantRepo = Depends(get_tenant_repo)
) -> AuthService:
    return AuthService(admin_repo, tenant_repo)

async def get_tenant_config_repo(db: AsyncSession = Depends(get_db)) -> ITenantConfigRepo:
    return PostgresTenantConfigRepo(db)

async def require_any_auth(
    token: Optional[HTTPAuthorizationCredentials] = Depends(reusable_oauth2),
    auth_service: AuthService = Depends(get_auth_service)
) -> dict:
    if not token:
        raise HTTPException(status_code=401, detail="Missing authorization token")
    return auth_service.verify_token(token.credentials)

async def require_admin(
    payload: dict = Depends(require_any_auth)
) -> dict:
    if payload["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return payload

async def require_tenant(
    payload: dict = Depends(require_any_auth)
) -> dict:
    if payload["role"] != "tenant":
        raise HTTPException(status_code=403, detail="Tenant access required")
    return payload

async def get_current_tenant_id(
    payload: dict = Depends(require_tenant)
) -> UUID:
    return UUID(payload["sub"])

async def get_active_tenant_id(
    payload: dict = Depends(require_any_auth),
    tenant_id: Optional[UUID] = Query(None),
    db: AsyncSession = Depends(get_db)
) -> UUID:
    """
    More flexible version of get_current_tenant_id.
    - For tenants: uses their sub claim (locked to their own ID).
    - For admins: uses the tenant_id from query params, or the dedicated System Admin tenant.
    """
    if payload["role"] == "admin":
        if tenant_id:
            return tenant_id
        
        # Dedicated System Admin ID
        SYSTEM_ADMIN_ID = UUID("00000000-0000-0000-0000-000000000000")
        
        # Ensure it exists in the DB to avoid ForeignKey errors
        from app.domain.models.tenant import Tenant
        from sqlalchemy import select
        from datetime import datetime
        
        result = await db.execute(select(Tenant).where(Tenant.id == SYSTEM_ADMIN_ID))
        tenant = result.scalar_one_or_none()
        
        if not tenant:
            # Create it on the fly
            new_tenant = Tenant(
                id=SYSTEM_ADMIN_ID,
                name="system-admin",
                display_name="System Administration",
                is_active=True,
                api_key="system_admin_reserved",
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            db.add(new_tenant)
            await db.flush() # Flush to make it available for the current transaction
            
        return SYSTEM_ADMIN_ID
    
    # For tenants, ignore query param and use their own ID from token
    return UUID(payload["sub"])

async def get_current_tenant(tenant_id: UUID = Depends(get_current_tenant_id)) -> UUID:
    return tenant_id

async def get_tenant_db(
    db: AsyncSession = Depends(get_db),
    _ = Depends(require_tenant)
) -> AsyncSession:
    return db

async def get_transaction_repo(db: AsyncSession = Depends(get_db)) -> ITransactionRepo:
    return PostgresTransactionRepo(db)

async def get_anomaly_repo(db: AsyncSession = Depends(get_db)) -> IAnomalyRepo:
    return PostgresAnomalyRepo(db)

async def get_feature_repo(db: AsyncSession = Depends(get_db)) -> IFeatureRepo:
    return PostgresFeatureRepo(db)

async def get_agent_log_repo(db: AsyncSession = Depends(get_db)) -> IAgentLogRepo:
    return PostgresAgentLogRepo(db)

def get_data_validation_service() -> DataValidationService:
    return DataValidationService(project_root="backend")

def get_drift_monitoring_service(
    db: AsyncSession = Depends(get_db),
    txn_repo: ITransactionRepo = Depends(get_transaction_repo),
    feature_repo: IFeatureRepo = Depends(get_feature_repo),
    anomaly_repo: IAnomalyRepo = Depends(get_anomaly_repo)
) -> DriftMonitoringService:
    return DriftMonitoringService(db=db, txn_repo=txn_repo, feature_repo=feature_repo, anomaly_repo=anomaly_repo, project_root="backend")

def get_ingestion_agent(
    llm: ILLMClient = Depends(get_llm_client),
    repo: ITransactionRepo = Depends(get_transaction_repo),
    validation_service: DataValidationService = Depends(get_data_validation_service)
) -> IngestionAgent:
    return IngestionAgent(llm=llm, txn_repo=repo, validation_service=validation_service)

def get_feature_pipeline(
    txn_repo: ITransactionRepo = Depends(get_transaction_repo),
    feature_repo: IFeatureRepo = Depends(get_feature_repo)
) -> FeaturePipeline:
    return FeaturePipeline(txn_repo=txn_repo, feature_repo=feature_repo)

def get_dashboard_service(db: AsyncSession = Depends(get_db)) -> DashboardService:
    return DashboardService(db)

def get_report_service(
    db: AsyncSession = Depends(get_db),
    llm: ILLMClient = Depends(get_llm_client)
) -> ReportService:
    return ReportService(db, llm)

def get_model_readiness_service(
    feature_repo: IFeatureRepo = Depends(get_feature_repo),
    txn_repo: ITransactionRepo = Depends(get_transaction_repo),
) -> ModelReadinessService:
    return ModelReadinessService(
        feature_repo=feature_repo,
        transaction_repo=txn_repo,
    )


def get_rule_engine() -> RuleEngineTool:
    return RuleEngineTool()

def get_statistical_engine() -> StatisticalEngineTool:
    return StatisticalEngineTool()

def get_isolation_forest() -> IsolationForestTool:
    global _isolation_forest
    if _isolation_forest is None:
        _isolation_forest = IsolationForestTool(
            model_path=settings.ISOLATION_FOREST_MODEL_PATH,
            model_uri=settings.ISOLATION_FOREST_MODEL_URI
        )
    return _isolation_forest

def reload_isolation_forest():
    global _isolation_forest
    _isolation_forest = IsolationForestTool(
        model_path=settings.ISOLATION_FOREST_MODEL_PATH,
        model_uri=settings.ISOLATION_FOREST_MODEL_URI
    )
    logger.info("Isolation Forest reloaded from registry")

def get_autoencoder() -> AutoencoderTool:
    global _autoencoder
    if _autoencoder is None:
        _autoencoder = AutoencoderTool(
            model_path=settings.AUTOENCODER_MODEL_PATH,
            scaler_path=settings.AUTOENCODER_SCALER_PATH,
            threshold_path=settings.AUTOENCODER_THRESHOLD_PATH,
            model_uri=settings.AUTOENCODER_MODEL_URI
        )
    return _autoencoder

def reload_autoencoder():
    global _autoencoder
    _autoencoder = AutoencoderTool(
        model_path=settings.AUTOENCODER_MODEL_PATH,
        scaler_path=settings.AUTOENCODER_SCALER_PATH,
        threshold_path=settings.AUTOENCODER_THRESHOLD_PATH,
        model_uri=settings.AUTOENCODER_MODEL_URI
    )
    logger.info("Autoencoder reloaded from registry")

async def get_lstm_forecaster() -> LSTMForecasterTool:
    global _lstm_forecaster
    if _lstm_forecaster is None:
        _lstm_forecaster = LSTMForecasterTool(
            model_path=settings.LSTM_MODEL_PATH,
            scaler_path=settings.LSTM_SCALER_PATH,
            threshold_path=settings.LSTM_THRESHOLD_PATH,
            model_uri=settings.LSTM_MODEL_URI
        )
    return _lstm_forecaster

def reload_lstm_forecaster():
    global _lstm_forecaster
    _lstm_forecaster = LSTMForecasterTool(
        model_path=settings.LSTM_MODEL_PATH,
        scaler_path=settings.LSTM_SCALER_PATH,
        threshold_path=settings.LSTM_THRESHOLD_PATH,
        model_uri=settings.LSTM_MODEL_URI
    )
    logger.info("LSTM Forecaster reloaded from registry")

async def get_investigator_agent(
    llm: ILLMClient = Depends(get_llm_client),
    rule_tool: RuleEngineTool = Depends(get_rule_engine),
    stat_tool: StatisticalEngineTool = Depends(get_statistical_engine),
    ml_tool: IsolationForestTool = Depends(get_isolation_forest),
    ae_tool: AutoencoderTool = Depends(get_autoencoder),
    lstm_tool: LSTMForecasterTool = Depends(get_lstm_forecaster),
    txn_repo: ITransactionRepo = Depends(get_transaction_repo),
    feature_repo: IFeatureRepo = Depends(get_feature_repo),
    anomaly_repo: IAnomalyRepo = Depends(get_anomaly_repo),
    agent_log_repo: IAgentLogRepo = Depends(get_agent_log_repo),
    config_repo: ITenantConfigRepo = Depends(get_tenant_config_repo),
    validation_service: DataValidationService = Depends(get_data_validation_service)
) -> InvestigatorAgent:
    return InvestigatorAgent(
        llm=llm,
        rule_tool=rule_tool,
        stat_tool=stat_tool,
        ml_tool=ml_tool,
        ae_tool=ae_tool,
        lstm_tool=lstm_tool,
        txn_repo=txn_repo,
        feature_repo=feature_repo,
        anomaly_repo=anomaly_repo,
        agent_log_repo=agent_log_repo,
        config_repo=config_repo,
        validation_service=validation_service
    )

def get_sql_copilot_agent(
    llm: ILLMClient = Depends(get_llm_client)
) -> SQLCopilotAgent:
    return SQLCopilotAgent(llm=llm)
