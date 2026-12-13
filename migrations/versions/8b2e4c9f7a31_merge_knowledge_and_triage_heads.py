"""merge knowledge embeddings and triage heads

Revision ID: 8b2e4c9f7a31
Revises: 1f4c2b8e7d90, 6d3a4f1c8b20
Create Date: 2026-12-13

"""
from typing import Sequence, Union


revision: str = "8b2e4c9f7a31"
down_revision: Union[str, Sequence[str], None] = (
    "1f4c2b8e7d90",
    "6d3a4f1c8b20",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
