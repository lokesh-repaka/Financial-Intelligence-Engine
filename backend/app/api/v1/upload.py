from fastapi import APIRouter, UploadFile, File, Depends, Request, BackgroundTasks, HTTPException, Query
import pandas as pd
import numpy as np
import io
import uuid
import json
import logging
import os
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from decimal import Decimal
from pydantic import BaseModel

from app.api.dependencies import (
    get_ingestion_agent, 
    get_active_tenant_id, 
    get_feature_pipeline, 
    get_preprocessing_service,
    get_transaction_repo,
    require_any_auth
)
from app.core.interfaces.repo_interface import ITransactionRepo
from app.services.preprocessing_service import PreprocessingService, PreprocessingReport
from app.domain.schemas.common import APIResponse, ResponseMeta
from app.core.exceptions import ValidationError, NotFoundError
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(dependencies=[Depends(require_any_auth)])

# --- Schemas for Two-Phase Flow ---

class RowEdit(BaseModel):
    row_index: int
    field: str
    new_value: Any

class ConfirmUploadRequest(BaseModel):
    row_edits: Optional[List[RowEdit]] = None
    include_flagged: bool = False
    excluded_row_indices: Optional[List[int]] = None

class ConfirmUploadResponse(BaseModel):
    job_id: str
    row_count: int
    excluded_count: int
    flagged_saved_count: int

# --- Simple Session Store (In-Memory for now, could be Redis) ---

class UploadSession(BaseModel):
    session_id: str
    tenant_id: str
    mapping: Dict[str, str]
    # We store the dataframe as JSON or Parquet in a temp file for memory efficiency
    data_path: str
    created_at: datetime
    expires_at: datetime

class UploadSessionStore:
    def __init__(self):
        self.sessions: Dict[str, UploadSession] = {}
        self.temp_dir = "/tmp/finintel_uploads"
        os.makedirs(self.temp_dir, exist_ok=True)

    def save(self, session_id: str, tenant_id: str, df: pd.DataFrame, mapping: Dict[str, str]):
        data_path = os.path.join(self.temp_dir, f"{session_id}.parquet")
        df.to_parquet(data_path)
        
        expires_at = datetime.utcnow() + timedelta(minutes=30)
        session = UploadSession(
            session_id=session_id,
            tenant_id=tenant_id,
            mapping=mapping,
            data_path=data_path,
            created_at=datetime.utcnow(),
            expires_at=expires_at
        )
        self.sessions[session_id] = session
        return session

    def get(self, session_id: str) -> Optional[Tuple[UploadSession, pd.DataFrame]]:
        session = self.sessions.get(session_id)
        if not session:
            return None
        
        if datetime.utcnow() > session.expires_at:
            self.delete(session_id)
            return None
            
        df = pd.read_parquet(session.data_path)
        return session, df

    def delete(self, session_id: str):
        session = self.sessions.pop(session_id, None)
        if session and os.path.exists(session.data_path):
            os.remove(session.data_path)

# Global store instance
session_store = UploadSessionStore()

@router.post("/csv", response_model=APIResponse[PreprocessingReport])
async def upload_csv(
    request: Request,
    file: UploadFile = File(...),
    agent = Depends(get_ingestion_agent),
    preprocessing: PreprocessingService = Depends(get_preprocessing_service),
    tenant_id: uuid.UUID = Depends(get_active_tenant_id)
):
    # 1. Validate file type
    if not file.filename.endswith('.csv'):
        raise ValidationError("Only CSV files are allowed")

    # 2. Read file
    contents = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(contents))
    except Exception as e:
        raise ValidationError(f"Failed to parse CSV: {str(e)}")

    # 3. Fast LLM mapping
    mapping_result = await agent.map_columns_fast(df)

    # 4. Run preprocessing pipeline
    _, report = preprocessing.run(df, mapping_result.mapping)
    
    # 5. Save session for confirmation
    session_id = str(uuid.uuid4())
    session_store.save(session_id, str(tenant_id), df, mapping_result.mapping)
    
    report.session_id = session_id

    # 6. Return report
    meta = ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    return APIResponse(
        success=True,
        data=report,
        meta=meta
    )

@router.post("/confirm/{session_id}", response_model=APIResponse[ConfirmUploadResponse])
async def confirm_upload(
    session_id: str,
    body: ConfirmUploadRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    repo: ITransactionRepo = Depends(get_transaction_repo),
    preprocessing: PreprocessingService = Depends(get_preprocessing_service),
    pipeline = Depends(get_feature_pipeline),
    tenant_id: uuid.UUID = Depends(get_active_tenant_id)
):
    # 1. Load session
    session_data = session_store.get(session_id)
    if not session_data:
        raise NotFoundError("Upload session not found or expired")
    
    session, df = session_data
    
    # Security check: Ensure session belongs to current tenant
    if session.tenant_id != str(tenant_id):
        raise HTTPException(status_code=403, detail="Unauthorized session access")

    # 2. Apply Preprocessing to get the standardized dataframe
    df_std, _ = preprocessing.run(df, session.mapping)
    
    # 3. Apply manual edits if any
    if body.row_edits:
        for edit in body.row_edits:
            if 0 <= edit.row_index < len(df_std):
                # Ensure the field is one of our standard columns
                if edit.field in df_std.columns:
                    # Apply edit to standardized DF
                    df_std.at[edit.row_index, edit.field] = edit.new_value
                    # Re-mark as not excluded if the user fixed a critical field
                    if edit.field in ["transaction_id", "amount", "date"]:
                        # We might need to re-validate this row specifically,
                        # for now we'll trust the edit and let the DB constraints/final check handle it.
                        df_std.at[edit.row_index, "_is_excluded"] = False

    # 4. Prepare records for insertion
    records = []
    
    def clean_for_json(d: Dict[str, Any]) -> Dict[str, Any]:
        """Converts non-serializable types (Numpy/Pandas) to standard Python types."""
        clean = {}
        for k, v in d.items():
            if pd.isna(v):
                clean[k] = None
            elif isinstance(v, (np.int64, np.int32)):
                clean[k] = int(v)
            elif isinstance(v, (np.float64, np.float32)):
                clean[k] = float(v)
            elif isinstance(v, (datetime, pd.Timestamp)):
                clean[k] = v.isoformat()
            elif isinstance(v, Decimal):
                clean[k] = float(v)
            else:
                clean[k] = v
        return clean

    for idx, row in df_std.iterrows():
        # Skip if excluded by preprocessing or explicitly by user
        if row["_is_excluded"]:
            continue
        
        if body.excluded_row_indices and idx in body.excluded_row_indices:
            continue
            
        # Skip flagged rows if user didn't want to include them
        if row["_is_flagged"] and not body.include_flagged:
            continue

        # Build record for DB
        record_date = row["date"]
        if not isinstance(record_date, datetime):
            record_date = pd.to_datetime(record_date).to_pydatetime()

        record = {
            "tenant_id": tenant_id,
            "transaction_id": str(row["transaction_id"]),
            "amount": Decimal(str(row["amount"])),
            "date": record_date,
            "user_id": str(row.get("user_id", "UNKNOWN")),
            "account_id": str(row.get("account_id", "UNKNOWN")),
            "vendor_id": str(row.get("vendor_id", "UNKNOWN")),
            "transaction_type": str(row.get("transaction_type", "UNCLASSIFIED")),
            "raw_csv_row": clean_for_json(row.to_dict()), 
            "mapped_data": {"mapping": session.mapping}
        }
        records.append(record)

    # 5. Bulk Insert
    inserted_count = 0
    if records:
        inserted_count = await repo.bulk_insert(records)
    
    # 6. Trigger pipeline
    background_tasks.add_task(pipeline.run, tenant_id, recompute_all=False)
    
    # 7. Cleanup
    session_store.delete(session_id)
    
    return APIResponse(
        success=True,
        data=ConfirmUploadResponse(
            job_id=str(uuid.uuid4()),
            row_count=inserted_count,
            excluded_count=len(df) - inserted_count,
            flagged_saved_count=sum(1 for r in records if r.get("raw_csv_row", {}).get("_is_flagged", False))
        ),
        meta=ResponseMeta(timestamp=datetime.utcnow(), request_id=request.state.request_id)
    )
