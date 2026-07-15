import uuid

from fastapi import APIRouter, Depends, HTTPException
from flowmind_db.models import KnowledgeDocument, User, Workspace
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.audit import record_audit
from app.deps import get_current_user, get_current_workspace, get_db
from app.schemas.knowledge import (
    KnowledgeDocumentCreate,
    KnowledgeDocumentDetailOut,
    KnowledgeDocumentOut,
    RetrievedChunk,
    SearchRequest,
    SearchResponse,
)
from app.services import rag

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.get("/documents", response_model=list[KnowledgeDocumentOut])
async def list_documents(
    workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> list[KnowledgeDocumentOut]:
    stmt = select(KnowledgeDocument).where(KnowledgeDocument.workspace_id == workspace.id).order_by(
        KnowledgeDocument.created_at.desc()
    )
    items = (await db.execute(stmt)).scalars().all()
    return [KnowledgeDocumentOut.model_validate(d) for d in items]


@router.post("/documents", response_model=KnowledgeDocumentOut, status_code=201)
async def create_document(
    payload: KnowledgeDocumentCreate,
    workspace: Workspace = Depends(get_current_workspace),
    db: AsyncSession = Depends(get_db),
) -> KnowledgeDocumentOut:
    document = await rag.ingest_document(
        db,
        workspace_id=workspace.id,
        title=payload.title,
        content=payload.content,
        source_path=f"kb/{payload.title.lower().replace(' ', '-')}.md",
        tags=payload.tags,
    )
    await db.commit()
    await db.refresh(document)
    return KnowledgeDocumentOut.model_validate(document)


@router.get("/documents/{document_id}", response_model=KnowledgeDocumentDetailOut)
async def get_document(
    document_id: uuid.UUID, workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> KnowledgeDocumentDetailOut:
    document = await db.get(KnowledgeDocument, document_id)
    if document is None or document.workspace_id != workspace.id:
        raise HTTPException(404, "Document not found")
    return KnowledgeDocumentDetailOut.model_validate(document)


@router.delete("/documents/{document_id}", status_code=204)
async def delete_document(
    document_id: uuid.UUID,
    workspace: Workspace = Depends(get_current_workspace),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    document = await db.get(KnowledgeDocument, document_id)
    if document is None or document.workspace_id != workspace.id:
        raise HTTPException(404, "Document not found")
    await record_audit(
        db, workspace_id=workspace.id, actor_id=current_user.id, action="knowledge_document.deleted",
        resource_type="knowledge_document", resource_id=document.id, metadata={"title": document.title},
    )
    await db.delete(document)
    await db.commit()


@router.post("/search", response_model=SearchResponse)
async def search_knowledge(
    payload: SearchRequest, workspace: Workspace = Depends(get_current_workspace), db: AsyncSession = Depends(get_db)
) -> SearchResponse:
    results = await rag.search(db, workspace_id=workspace.id, query=payload.query, top_k=payload.top_k)
    return SearchResponse(query=payload.query, results=[RetrievedChunk(**r) for r in results])
