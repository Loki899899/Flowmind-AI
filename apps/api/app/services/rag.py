"""Knowledge base ingestion + pgvector semantic search."""
from __future__ import annotations

import hashlib
import uuid

from flowmind_db.enums import EventType
from flowmind_db.models import Embedding, KnowledgeDocument
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.events import emit_event
from app.services.embeddings import embed_text, embed_texts

_MAX_CHUNK_CHARS = 800


def chunk_markdown(content: str, max_chars: int = _MAX_CHUNK_CHARS) -> list[str]:
    paragraphs = [p.strip() for p in content.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""
    for para in paragraphs:
        candidate = f"{current}\n\n{para}" if current else para
        if len(candidate) > max_chars and current:
            chunks.append(current)
            current = para
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks or [content.strip()[:max_chars]]


async def ingest_document(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    title: str,
    content: str,
    source_path: str,
    tags: list[str] | None = None,
) -> KnowledgeDocument:
    content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
    document = KnowledgeDocument(
        workspace_id=workspace_id,
        title=title,
        source_path=source_path,
        content_hash=content_hash,
        raw_content=content,
        tags=tags or [],
        chunk_count=0,
        indexed=False,
    )
    db.add(document)
    await db.flush()

    chunks = chunk_markdown(content)
    vectors = await embed_texts(chunks)
    for i, (chunk_text, vector) in enumerate(zip(chunks, vectors, strict=True)):
        db.add(
            Embedding(
                document_id=document.id,
                chunk_index=i,
                chunk_text=chunk_text,
                token_count=max(1, len(chunk_text) // 4),
                vector=vector,
            )
        )
    document.chunk_count = len(chunks)
    document.indexed = True
    await db.flush()

    await emit_event(
        db,
        workspace_id=workspace_id,
        type=EventType.DOCUMENT_INDEXED,
        source="knowledge_base",
        payload={"document_id": str(document.id), "title": title, "chunk_count": len(chunks)},
        entity_type="knowledge_document",
        entity_id=document.id,
    )
    return document


async def search(
    db: AsyncSession, *, workspace_id: uuid.UUID, query: str, top_k: int = 5
) -> list[dict]:
    query_vector = await embed_text(query)
    distance = Embedding.vector.cosine_distance(query_vector).label("distance")
    stmt = (
        select(Embedding, KnowledgeDocument.title, distance)
        .join(KnowledgeDocument, KnowledgeDocument.id == Embedding.document_id)
        .where(KnowledgeDocument.workspace_id == workspace_id)
        .order_by(distance)
        .limit(top_k)
    )
    rows = (await db.execute(stmt)).all()
    results = []
    for embedding, title, dist in rows:
        similarity = max(0.0, min(1.0, 1 - float(dist) / 2))
        results.append(
            {
                "document_id": str(embedding.document_id),
                "document_title": title,
                "chunk_text": embedding.chunk_text,
                "similarity": round(similarity, 4),
            }
        )
    return results
