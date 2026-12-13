"""improve knowledge full text search index

Revision ID: ecbfd155f23d
Revises: dc5213d73737
Create Date: 2026-12-12 21:15:49.615672

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ecbfd155f23d'
down_revision: Union[str, Sequence[str], None] = 'dc5213d73737'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

from alembic import op


def upgrade() -> None:
    op.execute("""
        DROP INDEX IF EXISTS ix_knowledge_chunks_content_fts;
    """)

    op.execute("""
        CREATE INDEX ix_knowledge_chunks_content_fts
        ON knowledge_chunks
        USING GIN (
            to_tsvector(
                'english',
                coalesce(content, '') || ' ' ||
                coalesce(section_title, '')
            )
        );
    """)


def downgrade() -> None:
    op.execute("""
        DROP INDEX IF EXISTS ix_knowledge_chunks_content_fts;
    """)

    op.execute("""
        CREATE INDEX ix_knowledge_chunks_content_fts
        ON knowledge_chunks
        USING GIN (to_tsvector('english', content));
    """)