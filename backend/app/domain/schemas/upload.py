from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Literal, Any
from uuid import UUID

class ColumnMapping(BaseModel):
    # Mapping from CSV column name to standardized column name
    mapping: Dict[str, str]
    confidence: float
    reasoning: str

class UploadResponse(BaseModel):
    job_id: str
    status: Literal["ingested", "partial", "failed"]
    row_count: int
    column_mapping: Dict[str, str]
    validation_errors: List[str]
    unmapped_columns: List[str]

class MappingRequest(BaseModel):
    csv_columns: List[str]
    standard_columns: List[List[str]] # e.g. [["transaction_id", "ID of the txn"], ...]
    sample_rows: List[Dict[str, Any]]

class MappingResult(BaseModel):
    mapping: Dict[str, str]
    confidence: float
    reasoning: str
