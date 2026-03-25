from fastapi import APIRouter, Depends, HTTPException, status, Form
from uuid import UUID
from typing import List, Optional
from app.api.dependencies import get_current_tenant, get_playbook_repo, get_db, get_embedding_service
from app.services.embedding_service import LocalEmbeddingService
from app.infrastructure.database.repositories.playbook_repo import PostgresPlaybookRepo
from sqlalchemy.ext.asyncio import AsyncSession
import json

router = APIRouter()

@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_playbook(
    anomaly_type: str = Form(...),
    description: str = Form(...),
    steps_json: str = Form(...), # JSON list of strings
    tenant_id: UUID = Depends(get_current_tenant),
    repo: PostgresPlaybookRepo = Depends(get_playbook_repo),
    embed_service: LocalEmbeddingService = Depends(get_embedding_service),
    db: AsyncSession = Depends(get_db)
):
    """
    Creates a remediation playbook and indexes it for Solver RAG.
    """
    try:
        steps = json.loads(steps_json)
        # Embedding based on description and steps
        text_to_embed = f"{anomaly_type}: {description} " + " ".join(steps)
        embedding = embed_service.embed_text(text_to_embed)
        
        data = {
            "tenant_id": tenant_id,
            "anomaly_type": anomaly_type,
            "description": description,
            "steps": steps,
            "embedding": embedding
        }
        
        playbook = await repo.create(data)
        await db.commit()
        
        return {"id": str(playbook.id), "type": playbook.anomaly_type, "status": "indexed"}
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))
