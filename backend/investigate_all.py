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

async def investigate_all(tenant_id_str: str):
    tenant_id = UUID(tenant_id_str)
    
    async with AsyncSessionLocal() as db:
        txn_repo = PostgresTransactionRepo(db)
        feature_repo = PostgresFeatureRepo(db)
        anomaly_repo = PostgresAnomalyRepo(db)
        log_repo = PostgresAgentLogRepo(db)
        config_repo = PostgresTenantConfigRepo(db)
        
        # 1. Get all transactions for tenant
        print(f"Fetching transactions for tenant {tenant_id}...")
        # Get transactions that don't have anomalies yet
        from sqlalchemy import text
        result = await db.execute(text("SELECT id FROM transactions WHERE tenant_id = :tid AND id NOT IN (SELECT transaction_id FROM anomalies) LIMIT 100"), {"tid": tenant_id})
        txn_ids = [row[0] for row in result.all()]
        
        print(f"Found {len(txn_ids)} transactions to analyze.")
        
        # 2. Process in batches
        batch_size = 20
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
        
        for i in range(0, len(txn_ids), batch_size):
            batch = txn_ids[i:i+batch_size]
            print(f"Processing batch {i//batch_size + 1}/{(len(txn_ids)-1)//batch_size + 1} ({len(batch)} txns)...")
            
            async def process_one(tid):
                context = AgentContext(transaction_id=tid, tenant_id=tenant_id)
                await agent.run(context)
                
            await asyncio.gather(*(process_one(tid) for tid in batch))
            await db.commit()
            print(f"Batch {i//batch_size + 1} committed.")

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        asyncio.run(investigate_all(sys.argv[1]))
    else:
        print("Usage: python3 investigate_all.py <tenant_id>")
