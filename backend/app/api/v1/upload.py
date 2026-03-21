from fastapi import APIRouter, UploadFile, File, Depends, Request, BackgroundTasks
import pandas as pd
import io
from app.api.dependencies import get_ingestion_agent, get_current_tenant, get_feature_pipeline
from app.core.interfaces.agent_interface import AgentContext
from app.domain.schemas.upload import UploadResponse
from app.domain.schemas.common import APIResponse, ResponseMeta
from app.core.exceptions import ValidationError
from app.config import settings
from datetime import datetime
from uuid import UUID

router = APIRouter()

@router.post("/csv", response_model=APIResponse[UploadResponse])
async def upload_csv(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    agent = Depends(get_ingestion_agent),
    pipeline = Depends(get_feature_pipeline),
    tenant_id: UUID = Depends(get_current_tenant)
):
    # 1. Validate file type
    if not file.filename.endswith('.csv'):
        raise ValidationError("Only CSV files are allowed")

    # 2. Validate file size
    contents = await file.read()
    if len(contents) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise ValidationError(f"File size exceeds limit of {settings.MAX_UPLOAD_SIZE_MB}MB")

    # 3. Load sample for LLM mapping
    try:
        df_sample = pd.read_csv(io.BytesIO(contents), nrows=3)
        df_columns = df_sample.columns.tolist()
        sample_rows = df_sample.to_dict(orient='records')
    except Exception as e:
        raise ValidationError(f"Failed to parse CSV: {str(e)}")

    # 4. Build AgentContext
    context = AgentContext(
        tenant_id=tenant_id,
        raw_data={
            "df_columns": df_columns,
            "sample_rows": sample_rows,
            "csv_content": contents
        }
    )

    # 5. Run agent
    result = await agent.run(context)
    
    if not result.success:
        raise ValidationError(f"Ingestion failed: {result.error}")

    # 6. Auto-trigger feature pipeline in background
    background_tasks.add_task(pipeline.run, tenant_id, recompute_all=False)

    # 7. Return response
    meta = ResponseMeta(timestamp=datetime.now(), request_id=request.state.request_id)
    return APIResponse(
        success=True,
        data=UploadResponse(**result.output),
        meta=meta
    )
