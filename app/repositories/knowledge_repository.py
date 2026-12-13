import re
from uuid import UUID

from sqlalchemy import func, literal_column, select
from sqlalchemy.orm import Session

from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_document import KnowledgeDocument


STOP_WORDS = {
    "what", "is", "the", "a", "an", "of", "in",
    "on", "for", "to", "and", "or", "how", "why",
    "when", "where", "which", "who", "does", "do",
    "can", "could", "would", "should", "tell", "me",
    "about", "please", "explain",
}


class KnowledgeRepository:

    def __init__(self, db: Session):
        self.db = db

    def _build_search_vector(self):
        combined_text = (
            func.coalesce(KnowledgeChunk.content, "")
            + " "
            + func.coalesce(KnowledgeChunk.section_title, "")
        )

        return func.to_tsvector("english", combined_text)

    def _base_statement(self, tenant_id: UUID):
        search_vector = self._build_search_vector()

        return (
            select(
                KnowledgeChunk,
                KnowledgeDocument.file_name,
                func.ts_rank_cd(
                    search_vector,
                    literal_column("search_query"),
                ).label("relevance_score"),
            )
            .join(
                KnowledgeDocument,
                KnowledgeChunk.document_id == KnowledgeDocument.id,
            )
            .where(
                KnowledgeChunk.tenant_id == tenant_id,
                KnowledgeDocument.tenant_id == tenant_id,
                KnowledgeDocument.status == "ready",
            )
        )

    def search_chunks(
        self,
        tenant_id: UUID,
        query: str,
        limit: int = 5,
    ):
        search_vector = self._build_search_vector()

        # First attempt: require all meaningful query terms.
        strict_query = func.plainto_tsquery("english", query)

        strict_statement = (
            select(
                KnowledgeChunk,
                KnowledgeDocument.file_name,
                func.ts_rank_cd(
                    search_vector,
                    strict_query,
                ).label("relevance_score"),
            )
            .join(
                KnowledgeDocument,
                KnowledgeChunk.document_id == KnowledgeDocument.id,
            )
            .where(
                KnowledgeChunk.tenant_id == tenant_id,
                KnowledgeDocument.tenant_id == tenant_id,
                KnowledgeDocument.status == "ready",
                search_vector.op("@@")(strict_query),
            )
            .order_by(
                func.ts_rank_cd(search_vector, strict_query).desc()
            )
            .limit(limit)
        )

        strict_results = self.db.execute(strict_statement).all()

        if strict_results:
            return strict_results

        # Fallback: match any meaningful query term.
        terms = re.findall(r"[a-zA-Z0-9]+", query.lower())

        meaningful_terms = list(dict.fromkeys(
            term for term in terms
            if term not in STOP_WORDS
        ))

        if not meaningful_terms:
            return []

        # Terms are extracted using a strict alphanumeric allowlist,
        # so user input cannot inject tsquery operators.
        or_query_text = " | ".join(meaningful_terms)
        relaxed_query = func.to_tsquery("english", or_query_text)

        relaxed_statement = (
            select(
                KnowledgeChunk,
                KnowledgeDocument.file_name,
                func.ts_rank_cd(
                    search_vector,
                    relaxed_query,
                ).label("relevance_score"),
            )
            .join(
                KnowledgeDocument,
                KnowledgeChunk.document_id == KnowledgeDocument.id,
            )
            .where(
                KnowledgeChunk.tenant_id == tenant_id,
                KnowledgeDocument.tenant_id == tenant_id,
                KnowledgeDocument.status == "ready",
                search_vector.op("@@")(relaxed_query),
            )
            .order_by(
                func.ts_rank_cd(search_vector, relaxed_query).desc()
            )
            .limit(limit)
        )

        return self.db.execute(relaxed_statement).all()