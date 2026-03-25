from abc import ABC, abstractmethod
from uuid import UUID
from typing import List, Optional, Tuple, Dict, Any
from app.domain.models.transaction import Transaction
from app.domain.models.anomaly import Anomaly
from app.domain.models.feature import Feature
from app.domain.models.agent_log import AgentLog
from app.domain.models.report import Report
from app.domain.models.tenant import Tenant
from app.domain.models.admin import Admin

class IAdminRepo(ABC):
    @abstractmethod
    async def get_by_username(self, username: str) -> Optional[Admin]:
        pass

    @abstractmethod
    async def get_by_id(self, id: UUID) -> Optional[Admin]:
        pass

    @abstractmethod
    async def update_last_login(self, id: UUID) -> None:
        pass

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

    @abstractmethod
    async def count_since(self, tenant_id: UUID, since_date: Any) -> int:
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

    @abstractmethod
    async def count_by_tenant(self, tenant_id: UUID) -> int:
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
    async def get_by_api_key_hash(self, api_key_hash: str) -> Optional[Tenant]:
        pass
    
    @abstractmethod
    async def get_by_id(self, id: UUID) -> Optional[Tenant]:
        pass

    @abstractmethod
    async def list_all(self) -> List[Tenant]:
        pass

    @abstractmethod
    async def create(self, tenant_data: Dict[str, Any]) -> Tenant:
        pass

    @abstractmethod
    async def update(self, id: UUID, tenant_data: Dict[str, Any]) -> Optional[Tenant]:
        pass

    @abstractmethod
    async def update_last_active(self, id: UUID) -> None:
        pass

class ITenantConfigRepo(ABC):
    @abstractmethod
    async def get_by_tenant(self, tenant_id: UUID) -> Optional[Dict[str, Any]]:
        pass

    @abstractmethod
    async def upsert(self, tenant_id: UUID, config_data: Dict[str, Any]) -> Dict[str, Any]:
        pass
