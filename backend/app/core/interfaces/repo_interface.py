from abc import ABC, abstractmethod
from uuid import UUID
from typing import List, Optional, Tuple, Dict, Any
from app.domain.models.transaction import Transaction
from app.domain.models.anomaly import Anomaly
from app.domain.models.feature import Feature
from app.domain.models.agent_log import AgentLog
from app.domain.models.report import Report
from app.domain.models.tenant import Tenant
from app.domain.models.contract import Contract
from app.domain.models.playbook import RemediationPlaybook
from app.domain.models.feedback import AnomalyFeedback

class ITransactionRepo(ABC):
    @abstractmethod
    async def bulk_insert(self, records: List[Dict[str, Any]]) -> int:
        pass

    @abstractmethod
    async def get_by_id(self, id: UUID) -> Optional[Transaction]:
        pass

    @abstractmethod
    async def list_paginated(self, page: int, limit: int, filters: Dict[str, Any]) -> Tuple[List[Transaction], int]:
        pass

    @abstractmethod
    async def get_by_tenant(self, tenant_id: UUID, filters: Dict[str, Any]) -> List[Transaction]:
        pass

    @abstractmethod
    async def get_unanalyzed_ids(self, tenant_id: UUID) -> List[UUID]:
        pass

class IAnomalyRepo(ABC):
    @abstractmethod
    async def upsert(self, anomaly_data: Dict[str, Any]) -> Anomaly:
        pass

    @abstractmethod
    async def get_by_transaction_id(self, txn_id: UUID) -> Optional[Anomaly]:
        pass

    @abstractmethod
    async def list_paginated(self, page: int, limit: int, filters: Dict[str, Any]) -> Tuple[List[Anomaly], int]:
        pass

    @abstractmethod
    async def get_summary_stats(self, tenant_id: UUID, date_from: Any, date_to: Any) -> Dict[str, Any]:
        pass

class IFeatureRepo(ABC):
    @abstractmethod
    async def upsert(self, feature_data: Dict[str, Any]) -> Feature:
        pass

    @abstractmethod
    async def bulk_upsert(self, records: List[Dict[str, Any]]) -> int:
        pass

    @abstractmethod
    async def get_by_transaction_id(self, txn_id: UUID) -> Optional[Feature]:
        pass

class IAgentLogRepo(ABC):
    @abstractmethod
    async def append_log(self, log_data: Dict[str, Any]) -> AgentLog:
        pass

    @abstractmethod
    async def get_logs_for_transaction(self, txn_id: UUID) -> List[AgentLog]:
        pass

    @abstractmethod
    async def get_recent_logs_for_tenant(self, tenant_id: UUID, limit: int = 20) -> List[AgentLog]:
        pass

class ITenantRepo(ABC):
    @abstractmethod
    async def get_by_api_key(self, api_key: str) -> Optional[Tenant]:
        pass
    
    @abstractmethod
    async def get_by_id(self, id: UUID) -> Optional[Tenant]:
        pass

    @abstractmethod
    async def create(self, tenant_data: Dict[str, Any]) -> Tenant:
        pass

class ITenantConfigRepo(ABC):
    @abstractmethod
    async def get_by_tenant(self, tenant_id: UUID) -> Optional[Dict[str, Any]]:
        pass

    @abstractmethod
    async def upsert(self, tenant_id: UUID, config_data: Dict[str, Any]) -> Dict[str, Any]:
        pass

class IContractRepo(ABC):
    @abstractmethod
    async def create(self, data: Dict[str, Any]) -> Contract:
        pass

    @abstractmethod
    async def get_by_id(self, contract_id: UUID) -> Optional[Contract]:
        pass

    @abstractmethod
    async def search_evidence(self, tenant_id: UUID, embedding: List[float], limit: int = 3) -> List[Dict[str, Any]]:
        pass

class IPlaybookRepo(ABC):
    @abstractmethod
    async def create(self, data: Dict[str, Any]) -> RemediationPlaybook:
        pass

    @abstractmethod
    async def search_remediation(self, tenant_id: UUID, embedding: List[float], limit: int = 1) -> Optional[Dict[str, Any]]:
        pass

class IFeedbackRepo(ABC):
    @abstractmethod
    async def create(self, data: Dict[str, Any]) -> AnomalyFeedback:
        pass

    @abstractmethod
    async def get_by_anomaly_id(self, anomaly_id: UUID) -> Optional[AnomalyFeedback]:
        pass

    @abstractmethod
    async def get_unprocessed_count(self, tenant_id: UUID) -> int:
        pass

    @abstractmethod
    async def mark_processed(self, tenant_id: UUID):
        pass
