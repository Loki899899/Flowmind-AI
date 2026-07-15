import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class KnowledgeDocumentCreate(BaseModel):
    title: str
    content: str
    tags: list[str] = []


class KnowledgeDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    source_path: str
    tags: list[str]
    chunk_count: int
    indexed: bool
    created_at: datetime


class KnowledgeDocumentDetailOut(KnowledgeDocumentOut):
    raw_content: str


class SearchRequest(BaseModel):
    query: str
    top_k: int = 5


class RetrievedChunk(BaseModel):
    document_id: uuid.UUID
    document_title: str
    chunk_text: str
    similarity: float


class SearchResponse(BaseModel):
    query: str
    results: list[RetrievedChunk]
