"""add knowledge chunk full text index

Revision ID: dc5213d73737
Revises: d307b4fb24c0
Create Date: 2026-12-12 20:55:04.906928

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'dc5213d73737'
down_revision: Union[str, Sequence[str], None] = 'd307b4fb24c0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE INDEX ix_knowledge_chunks_content_fts
        ON knowledge_chunks
        USING GIN (to_tsvector('english', content));
    """)


def downgrade() -> None:
    op.execute("""
        DROP INDEX IF EXISTS ix_knowledge_chunks_content_fts;
    """)
