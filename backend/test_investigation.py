import asyncio
from uuid import UUID
from app.api.dependencies import get_llm_client, get_rule_engine, get_statistical_engine, get_isolation_forest, get_autoencoder, get_lstm_forecaster
from app.infrastructure.database.session import AsyncSessionLocal
from app.infrastructure.database.repositories.transaction_repo import PostgresTransactionRepo
from app.infrastructure.database.repositories.feature_repo import PostgresFeatureRepo
from app.infrastructure.database.repositories.anomaly_repo import PostgresAnomalyRepo
from app.infrastructure.database.repositories.agent_log_repo import PostgresAgentLogRepo
from app.infrastructure.database.repositories.tenant_config_repo import PostgresTenantConfigRepo
from app.agents.investigator_agent import InvestigatorAgent
from app.core.interfaces.agent_interface import AgentContext
from app.services.data_validation_service import DataValidationService

async def test_investigation(txn_id_str: str, tenant_id_str: str):
    txn_id = UUID(txn_id_str)
    tenant_id = UUID(tenant_id_str)
    
    async with AsyncSessionLocal() as db:
        txn_repo = PostgresTransactionRepo(db)
        feature_repo = PostgresFeatureRepo(db)
        anomaly_repo = PostgresAnomalyRepo(db)
        log_repo = PostgresAgentLogRepo(db)
        config_repo = PostgresTenantConfigRepo(db)
        
        lstm_tool = await get_lstm_forecaster()
        validation_service = DataValidationService(project_root="backend")
        
        agent = InvestigatorAgent(
            llm=get_llm_client(),
            rule_tool=get_rule_engine(),
            stat_tool=get_statistical_engine(),
            ml_tool=get_isolation_forest(),
            ae_tool=get_autoencoder(),
            lstm_tool=lstm_tool,
            txn_repo=txn_repo,
            feature_repo=feature_repo,
            anomaly_repo=anomaly_repo,
            agent_log_repo=log_repo,
            config_repo=config_repo,
            validation_service=validation_service
        )
        
        context = AgentContext(transaction_id=txn_id, tenant_id=tenant_id)
        
        print(f"Investigating transaction {txn_id}...")
        async for step in agent.stream_run(context):
            print(f"Step: {step.get('step_type') or step.get('type')} - {step.get('content') or step.get('output')}")
        
        await db.commit()

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 2:
        asyncio.run(test_investigation(sys.argv[1], sys.argv[2]))
    else:
        print("Usage: python3 test_investigation.py <txn_id> <tenant_id>")



