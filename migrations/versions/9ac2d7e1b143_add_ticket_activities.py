"""add ticket activities

Revision ID: 9ac2d7e1b143
Revises: 30e1e7f92e3b
Create Date: 2026-12-11 23:09:16.842951

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9ac2d7e1b143"
down_revision: Union[str, Sequence[str], None] = "30e1e7f92e3b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_ticket_tenant_id",
        "tickets",
        ["tenant_id", "id"],
    )
    op.create_table(
        "ticket_activities",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("ticket_id", sa.UUID(), nullable=False),
        sa.Column("activity_type", sa.String(length=50), nullable=False),
        sa.Column("actor_type", sa.String(length=50), nullable=True),
        sa.Column("actor_id", sa.UUID(), nullable=True),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("old_status", sa.String(length=50), nullable=True),
        sa.Column("new_status", sa.String(length=50), nullable=True),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "ticket_id"],
            ["tickets.tenant_id", "tickets.id"],
            name="fk_ticket_activity_tenant_ticket",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ticket_activities_tenant_ticket_created",
        "ticket_activities",
        ["tenant_id", "ticket_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ticket_activities_tenant_ticket_created",
        table_name="ticket_activities",
    )
    op.drop_table("ticket_activities")
    op.drop_constraint("uq_ticket_tenant_id", "tickets", type_="unique")
