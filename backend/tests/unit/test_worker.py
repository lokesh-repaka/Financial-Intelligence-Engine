import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from uuid import uuid4
from app.worker import run_full_pipeline_task

def test_run_full_pipeline_task_logic():
    # Arrange
    tenant_id = uuid4()
    
    with patch('app.infrastructure.database.session.AsyncSessionLocal') as mock_session_cls, \
         patch('app.agents.investigator_agent.InvestigatorAgent') as mock_agent_cls, \
         patch('app.services.feature_pipeline.FeaturePipeline') as mock_pipeline_cls, \
         patch('app.infrastructure.database.repositories.transaction_repo.PostgresTransactionRepo') as mock_txn_repo_cls, \
         patch('app.infrastructure.database.repositories.anomaly_repo.PostgresAnomalyRepo') as mock_anomaly_repo_cls, \
         patch('app.infrastructure.database.repositories.feature_repo.PostgresFeatureRepo') as mock_feature_repo_cls, \
         patch('app.infrastructure.database.repositories.agent_log_repo.PostgresAgentLogRepo') as mock_log_repo_cls, \
         patch('app.infrastructure.database.repositories.tenant_config_repo.PostgresTenantConfigRepo') as mock_config_repo_cls:
        
        mock_db = AsyncMock()
        mock_session_cls.return_value.__aenter__.return_value = mock_db
        
        mock_pipeline = mock_pipeline_cls.return_value
        mock_pipeline.run = AsyncMock()
        
        mock_agent = mock_agent_cls.return_value
        mock_agent.run = AsyncMock()
        
        mock_txn_repo = mock_txn_repo_cls.return_value
        mock_txn_repo.get_unanalyzed_ids = AsyncMock(return_value=[uuid4()])
        
        # Act
        # Mock update_state on the task object itself
        with patch.object(run_full_pipeline_task, 'update_state') as mock_update:
            # When calling a bound task, 'self' is the task object itself
            run_full_pipeline_task(str(tenant_id))
            
            # Assert
            assert mock_pipeline.run.called
            assert mock_agent.run.called
            assert mock_update.called
