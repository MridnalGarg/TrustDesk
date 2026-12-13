"""add knowledge chunk embeddings

Revision ID: 1f4c2b8e7d90
Revises: ecbfd155f23d
Create Date: 2026-12-13 17:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector


revision: str = "1f4c2b8e7d90"
down_revision: Union[str, Sequence[str], None] = "ecbfd155f23d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.add_column(
        "knowledge_chunks",
        sa.Column("embedding", Vector(384), nullable=True),
    )
    op.execute("""
        CREATE INDEX ix_knowledge_chunks_embedding_cosine
        ON knowledge_chunks
        USING hnsw (embedding vector_cosine_ops)
        WHERE embedding IS NOT NULL
    """)


def downgrade() -> None:
    op.execute("""
        DROP INDEX IF EXISTS ix_knowledge_chunks_embedding_cosine
    """)
    op.drop_column("knowledge_chunks", "embedding")

