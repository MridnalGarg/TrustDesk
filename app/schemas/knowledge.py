from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class KnowledgeDocumentResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    file_name: str
    file_type: str
    file_size: int
    file_hash: str
    status: str
    error_message: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    limit: int = Field(default=5, ge=1, le=20)


class KnowledgeSearchResult(BaseModel):
    tenant_id: UUID
    document_id: UUID
    file_name: str
    chunk_id: UUID
    chunk_index: int
    content: str
    page_number: int | None
    section_title: str | None
    relevance_score: float


class KnowledgeSearchResponse(BaseModel):
    query: str
    results: list[KnowledgeSearchResult]