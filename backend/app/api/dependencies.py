from typing import Optional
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
from app.infrastructure.database.repositories.tenant_config_repo import PostgresTenantConfigRepo
from app.infrastructure.database.repositories.contract_repo import PostgresContractRepo
from app.infrastructure.database.repositories.playbook_repo import PostgresPlaybookRepo
from app.infrastructure.database.repositories.feedback_repo import PostgresFeedbackRepo
from app.core.interfaces.repo_interface import ITransactionRepo, IAnomalyRepo, IFeatureRepo, IAgentLogRepo, ITenantRepo, ITenantConfigRepo, IContractRepo, IPlaybookRepo, IFeedbackRepo
from app.core.interfaces.llm_interface import ILLMClient
from app.infrastructure.llm.openai_client import OpenAIClient
from app.agents.ingestion_agent import IngestionAgent
from app.agents.investigator_agent import InvestigatorAgent
from app.agents.sql_copilot_agent import SQLCopilotAgent
from app.agents.fact_rag_agent import FactRAGAgent
from app.agents.solver_rag_agent import SolverRAGAgent
from app.services.feature_pipeline import FeaturePipeline
from app.services.dashboard_service import DashboardService
from app.services.report_service import ReportService
from app.services.embedding_service import LocalEmbeddingService
from app.services.confidence_engine import ConfidenceEngine
from app.tools.data_tools.rule_engine import RuleEngineTool
from app.tools.data_tools.stat_engine import StatisticalEngineTool
from app.tools.data_tools.duplicate_detector import DuplicateDetectorTool
from app.tools.ml_tools.isolation_forest import IsolationForestTool
from app.tools.ml_tools.autoencoder import AutoencoderTool
from app.tools.ml_tools.lstm_forecaster import LSTMForecasterTool
from app.tools.ml_tools.prophet_trend import ProphetTrendTool
from app.tools.ml_tools.kmeans_peer import KMeansPeerTool
from app.core.security import ALGORITHM

reusable_oauth2 = HTTPBearer(auto_error=False)
_llm_client: Optional[ILLMClient] = None
_isolation_forest: Optional[IsolationForestTool] = None
_autoencoder: Optional[AutoencoderTool] = None
_lstm_forecaster: Optional[LSTMForecasterTool] = None
_prophet_trend: Optional[ProphetTrendTool] = None
_kmeans_peer: Optional[KMeansPeerTool] = None
_duplicate_detector: Optional[DuplicateDetectorTool] = None
_embedding_service: Optional[LocalEmbeddingService] = None

def get_llm_client() -> ILLMClient:
    global _llm_client
    if _llm_client is None:
        _llm_client = OpenAIClient(api_key=settings.OPENAI_API_KEY, model=settings.LLM_MODEL)
    return _llm_client

def get_embedding_service() -> LocalEmbeddingService:
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = LocalEmbeddingService()
    return _embedding_service

async def get_tenant_repo(db: AsyncSession = Depends(get_db)) -> ITenantRepo:
    return PostgresTenantRepo(db)

async def get_tenant_config_repo(db: AsyncSession = Depends(get_db)) -> ITenantConfigRepo:
    return PostgresTenantConfigRepo(db)

async def require_auth(
    token: Optional[HTTPAuthorizationCredentials] = Depends(reusable_oauth2),
    token_query: Optional[str] = Query(None),
    tenant_repo: ITenantRepo = Depends(get_tenant_repo)
) -> UUID:
    # 1. Try header first (FastAPI HTTPBearer)
    # 2. Try query param next (for direct <a> link clicks)
    auth_token = None
    if token:
        auth_token = token.credentials
    elif token_query:
        auth_token = token_query

    # --- TEMPORARY TEST BYPASS ---
    # In a real app, you would validate 'auth_token' here via JWT
    return UUID('7ff52b37-c991-4ac7-a9d1-0905220c8b5c')
    # -----------------------------

async def get_current_tenant(tenant_id: UUID = Depends(require_auth)) -> UUID:
    return tenant_id

async def get_tenant_db(
    db: AsyncSession = Depends(get_db),
    tenant_id: UUID = Depends(get_current_tenant)
) -> AsyncSession:
    # Removed SET LOCAL app.current_tenant_id because it causes InterfaceError in async loops
    return db

async def get_transaction_repo(db: AsyncSession = Depends(get_db)) -> ITransactionRepo:
    return PostgresTransactionRepo(db)

async def get_anomaly_repo(db: AsyncSession = Depends(get_db)) -> IAnomalyRepo:
    return PostgresAnomalyRepo(db)

async def get_feature_repo(db: AsyncSession = Depends(get_db)) -> IFeatureRepo:
    return PostgresFeatureRepo(db)

async def get_agent_log_repo(db: AsyncSession = Depends(get_db)) -> IAgentLogRepo:
    return PostgresAgentLogRepo(db)

async def get_contract_repo(db: AsyncSession = Depends(get_db)) -> IContractRepo:
    return PostgresContractRepo(db)

async def get_playbook_repo(db: AsyncSession = Depends(get_db)) -> IPlaybookRepo:
    return PostgresPlaybookRepo(db)

async def get_feedback_repo(db: AsyncSession = Depends(get_db)) -> IFeedbackRepo:
    return PostgresFeedbackRepo(db)

def get_ingestion_agent(
    llm: ILLMClient = Depends(get_llm_client),
    repo: ITransactionRepo = Depends(get_transaction_repo)
) -> IngestionAgent:
    return IngestionAgent(llm=llm, txn_repo=repo)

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

def get_rule_engine() -> RuleEngineTool:
    return RuleEngineTool()

def get_statistical_engine() -> StatisticalEngineTool:
    return StatisticalEngineTool()

def get_duplicate_detector(
    repo: ITransactionRepo = Depends(get_transaction_repo)
) -> DuplicateDetectorTool:
    global _duplicate_detector
    if _duplicate_detector is None:
        _duplicate_detector = DuplicateDetectorTool(txn_repo=repo)
    return _duplicate_detector

def get_isolation_forest() -> IsolationForestTool:
    global _isolation_forest
    if _isolation_forest is None:
        _isolation_forest = IsolationForestTool(model_path=settings.ISOLATION_FOREST_MODEL_PATH)
    return _isolation_forest

def get_autoencoder() -> AutoencoderTool:
    global _autoencoder
    if _autoencoder is None:
        _autoencoder = AutoencoderTool(
            model_path=settings.AUTOENCODER_MODEL_PATH,
            scaler_path=settings.AUTOENCODER_SCALER_PATH,
            threshold_path=settings.AUTOENCODER_THRESHOLD_PATH
        )
    return _autoencoder

async def get_lstm_forecaster() -> LSTMForecasterTool:
    global _lstm_forecaster
    if _lstm_forecaster is None:
        _lstm_forecaster = LSTMForecasterTool(
            model_path=settings.LSTM_MODEL_PATH,
            scaler_path=settings.LSTM_SCALER_PATH,
            threshold_path=settings.LSTM_THRESHOLD_PATH
        )
    return _lstm_forecaster

def get_prophet_trend() -> ProphetTrendTool:
    global _prophet_trend
    if _prophet_trend is None:
        _prophet_trend = ProphetTrendTool()
    return _prophet_trend

def get_kmeans_peer() -> KMeansPeerTool:
    global _kmeans_peer
    if _kmeans_peer is None:
        _kmeans_peer = KMeansPeerTool()
    return _kmeans_peer

def get_fact_rag_agent(
    repo: IContractRepo = Depends(get_contract_repo),
    embed: LocalEmbeddingService = Depends(get_embedding_service)
) -> FactRAGAgent:
    return FactRAGAgent(contract_repo=repo, embedding_service=embed)

def get_solver_rag_agent(
    repo: IPlaybookRepo = Depends(get_playbook_repo),
    embed: LocalEmbeddingService = Depends(get_embedding_service)
) -> SolverRAGAgent:
    return SolverRAGAgent(playbook_repo=repo, embedding_service=embed)

async def get_investigator_agent(
    llm: ILLMClient = Depends(get_llm_client),
    rule_tool: RuleEngineTool = Depends(get_rule_engine),
    stat_tool: StatisticalEngineTool = Depends(get_statistical_engine),
    duplicate_tool: DuplicateDetectorTool = Depends(get_duplicate_detector),
    ml_tool: IsolationForestTool = Depends(get_isolation_forest),
    ae_tool: AutoencoderTool = Depends(get_autoencoder),
    lstm_tool: LSTMForecasterTool = Depends(get_lstm_forecaster),
    prophet_tool: ProphetTrendTool = Depends(get_prophet_trend),
    kmeans_tool: KMeansPeerTool = Depends(get_kmeans_peer),
    fact_rag: FactRAGAgent = Depends(get_fact_rag_agent),
    solver_rag: SolverRAGAgent = Depends(get_solver_rag_agent),
    txn_repo: ITransactionRepo = Depends(get_transaction_repo),
    feature_repo: IFeatureRepo = Depends(get_feature_repo),
    anomaly_repo: IAnomalyRepo = Depends(get_anomaly_repo),
    agent_log_repo: IAgentLogRepo = Depends(get_agent_log_repo),
    config_repo: ITenantConfigRepo = Depends(get_tenant_config_repo)
) -> InvestigatorAgent:
    # Note: We can't use local db directly in ConfidenceEngine here without a session
    # but InvestigatorAgent gets it in stream_run. For now passing None or logic to get it.
    return InvestigatorAgent(
        llm=llm,
        rule_tool=rule_tool,
        stat_tool=stat_tool,
        duplicate_tool=duplicate_tool,
        ml_tool=ml_tool,
        ae_tool=ae_tool,
        lstm_tool=lstm_tool,
        prophet_tool=prophet_tool,
        kmeans_tool=kmeans_tool,
        fact_rag=fact_rag,
        solver_rag=solver_rag,
        confidence_engine=None, # Created on the fly in worker or injected later
        txn_repo=txn_repo,
        feature_repo=feature_repo,
        anomaly_repo=anomaly_repo,
        agent_log_repo=agent_log_repo,
        config_repo=config_repo
    )

def get_sql_copilot_agent(
    llm: ILLMClient = Depends(get_llm_client),
    fact_rag: FactRAGAgent = Depends(get_fact_rag_agent),
    solver_rag: SolverRAGAgent = Depends(get_solver_rag_agent)
) -> SQLCopilotAgent:
    return SQLCopilotAgent(llm=llm, fact_rag=fact_rag, solver_rag=solver_rag)
