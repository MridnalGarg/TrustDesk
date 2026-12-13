"""persist separate triage assessment signals

Revision ID: bc51d2e8a40f
Revises: 8b2e4c9f7a31
Create Date: 2026-12-14

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "bc51d2e8a40f"
down_revision: Union[str, Sequence[str], None] = "8b2e4c9f7a31"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "ticket_triage_results",
        sa.Column("evidence_strength", sa.JSON(), nullable=True),
    )
    op.add_column(
        "ticket_triage_results",
        sa.Column("decision_confidence", sa.String(length=10), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("ticket_triage_results", "decision_confidence")
    op.drop_column("ticket_triage_results", "evidence_strength")
