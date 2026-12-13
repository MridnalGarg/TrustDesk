import re
from uuid import UUID

from sqlalchemy import func, literal_column, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_document import KnowledgeDocument
from app.services.embedding_adapter import SentenceTransformerEmbeddingAdapter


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
        candidate_limit = max(limit * 4, 20)
        search_vector = self._build_search_vector()
        strict_query = func.plainto_tsquery("english", query)

        strict_statement = (
            select(
                KnowledgeChunk,
                KnowledgeDocument.file_name,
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
            .order_by(func.ts_rank_cd(search_vector, strict_query).desc())
            .limit(candidate_limit)
        )

        lexical_results = self.db.execute(strict_statement).all()

        if not lexical_results:
            terms = re.findall(r"[a-zA-Z0-9]+", query.lower())
            meaningful_terms = list(dict.fromkeys(
                term for term in terms
                if term not in STOP_WORDS
            ))

            if meaningful_terms:
                relaxed_query = func.to_tsquery(
                    "english",
                    " | ".join(meaningful_terms),
                )
                relaxed_statement = (
                    select(
                        KnowledgeChunk,
                        KnowledgeDocument.file_name,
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
                    .limit(candidate_limit)
                )
                lexical_results = self.db.execute(relaxed_statement).all()

        vector_results = []
        try:
            query_embedding = SentenceTransformerEmbeddingAdapter().embed_query(query)

            vector_statement = (
                select(
                    KnowledgeChunk,
                    KnowledgeDocument.file_name,
                )
                .join(
                    KnowledgeDocument,
                    KnowledgeChunk.document_id == KnowledgeDocument.id,
                )
                .where(
                    KnowledgeChunk.tenant_id == tenant_id,
                    KnowledgeDocument.tenant_id == tenant_id,
                    KnowledgeDocument.status == "ready",
                    KnowledgeChunk.embedding.is_not(None),
                )
                .order_by(
                    KnowledgeChunk.embedding.cosine_distance(query_embedding).asc()
                )
                .limit(candidate_limit)
            )
            vector_results = self.db.execute(vector_statement).all()
        except (ImportError, RuntimeError, SQLAlchemyError):
            vector_results = []
            if self.db.in_transaction():
                self.db.rollback()

        fused_scores = {}
        result_payload = {}

        for rank, row in enumerate(lexical_results, start=1):
            chunk, file_name = row
            fused_scores[chunk.id] = fused_scores.get(chunk.id, 0.0) + 1.0 / (60 + rank)
            result_payload[chunk.id] = (chunk, file_name)

        for rank, row in enumerate(vector_results, start=1):
            chunk, file_name = row
            fused_scores[chunk.id] = fused_scores.get(chunk.id, 0.0) + 1.0 / (60 + rank)
            result_payload[chunk.id] = (chunk, file_name)

        ranked_ids = sorted(
            fused_scores,
            key=lambda chunk_id: (-fused_scores[chunk_id], str(chunk_id)),
        )[:limit]

        return [
            (
                result_payload[chunk_id][0],
                result_payload[chunk_id][1],
                fused_scores[chunk_id],
            )
            for chunk_id in ranked_ids
        ]