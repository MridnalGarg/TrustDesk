from uuid import UUID

from sqlalchemy.orm import Session

from app.repositories.knowledge_repository import KnowledgeRepository
from app.schemas.knowledge import (
    KnowledgeSearchResponse,
    KnowledgeSearchResult,
)


class KnowledgeSearchService:

    def __init__(self, db: Session):
        self.repository = KnowledgeRepository(db)

    def search(
        self,
        tenant_id: UUID,
        query: str,
        limit: int = 5,
    ) -> KnowledgeSearchResponse:

        rows = self.repository.search_chunks(
            tenant_id=tenant_id,
            query=query,
            limit=limit,
        )

        results = []

        for chunk, file_name, score in rows:
            results.append(
                KnowledgeSearchResult(
                    tenant_id=chunk.tenant_id,
                    document_id=chunk.document_id,
                    file_name=file_name,
                    chunk_id=chunk.id,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    page_number=chunk.page_number,
                    section_title=chunk.section_title,
                    relevance_score=float(score),
                )
            )

        return KnowledgeSearchResponse(
            query=query,
            results=results,
        )