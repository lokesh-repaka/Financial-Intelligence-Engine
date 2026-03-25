from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from uuid import UUID
from typing import List, Optional, Dict
from app.api.dependencies import get_current_tenant, get_contract_repo, get_db, get_embedding_service
from app.services.embedding_service import LocalEmbeddingService
from app.infrastructure.database.repositories.contract_repo import PostgresContractRepo
from sqlalchemy.ext.asyncio import AsyncSession
import json

router = APIRouter()

@router.post("/", status_code=status.HTTP_201_CREATED)
async def upload_contract(
    title: str = Form(...),
    raw_text: str = Form(...),
    vendor_id: Optional[str] = Form(None),
    metadata_json: Optional[str] = Form(None),
    tenant_id: UUID = Depends(get_current_tenant),
    repo: PostgresContractRepo = Depends(get_contract_repo),
    embed_service: LocalEmbeddingService = Depends(get_embedding_service),
    db: AsyncSession = Depends(get_db)
):
    """
    Uploads a contract, generates local embeddings, and saves to vector store.
    """
    try:
        # 1. Generate local embedding
        embedding = embed_service.embed_text(raw_text)
        
        # 2. Parse metadata if provided
        meta = {}
        if metadata_json:
            meta = json.loads(metadata_json)
            
        # 3. Save
        data = {
            "tenant_id": tenant_id,
            "vendor_id": vendor_id,
            "title": title,
            "raw_text": raw_text,
            "embedding": embedding,
            "metadata_json": meta
        }
        
        contract = await repo.create(data)
        await db.commit()
        
        return {"id": str(contract.id), "title": contract.title, "status": "indexed"}
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/", response_model=List[Dict])
async def list_contracts(
    tenant_id: UUID = Depends(get_current_tenant),
    repo: PostgresContractRepo = Depends(get_contract_repo)
):
    contracts = await repo.get_by_tenant(tenant_id)
    return [{"id": str(c.id), "title": c.title, "vendor_id": c.vendor_id, "created_at": c.created_at} for c in contracts]

@router.get("/search")
async def search_evidence(
    query: str,
    limit: int = 3,
    tenant_id: UUID = Depends(get_current_tenant),
    repo: PostgresContractRepo = Depends(get_contract_repo),
    embed_service: LocalEmbeddingService = Depends(get_embedding_service)
):
    """
    Directly query the contract vector store for specific evidence.
    """
    embedding = embed_service.embed_text(query)
    results = await repo.search_evidence(tenant_id, embedding, limit=limit)
    return results
