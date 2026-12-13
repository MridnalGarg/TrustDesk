"""add ticket triage tables

Revision ID: 6d3a4f1c8b20
Revises: ecbfd155f23d
Create Date: 2026-12-13

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "6d3a4f1c8b20"
down_revision: Union[str, Sequence[str], None] = "ecbfd155f23d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ticket_triage_results",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("ticket_id", sa.UUID(), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("intent", sa.String(length=50), nullable=False),
        sa.Column("model_priority", sa.String(length=20), nullable=False),
        sa.Column("priority", sa.String(length=20), nullable=False),
        sa.Column("sentiment", sa.String(length=20), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("escalation_required", sa.Boolean(), nullable=False),
        sa.Column("escalation_reasons", sa.JSON(), nullable=False),
        sa.Column("confidence_scores", sa.JSON(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("model_name", sa.String(length=255), nullable=False),
        sa.Column("model_version", sa.String(length=255), nullable=False),
        sa.Column("prompt_version", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id", "ticket_id"],
            ["tickets.tenant_id", "tickets.id"],
            name="fk_ticket_triage_tenant_ticket",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ticket_triage_results_tenant_id",
        "ticket_triage_results",
        ["tenant_id"],
        unique=False,
    )
    op.create_index(
        "ix_ticket_triage_results_tenant_ticket_created",
        "ticket_triage_results",
        ["tenant_id", "ticket_id", "created_at"],
        unique=False,
    )

    op.create_table(
        "agent_execution_traces",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("ticket_id", sa.UUID(), nullable=False),
        sa.Column("agent_type", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("model_name", sa.String(length=255), nullable=False),
        sa.Column("model_version", sa.String(length=255), nullable=False),
        sa.Column("prompt_version", sa.String(length=100), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(length=100), nullable=True),
        sa.Column("request_metadata", sa.JSON(), nullable=True),
        sa.Column("response_metadata", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(
            ["tenant_id", "ticket_id"],
            ["tickets.tenant_id", "tickets.id"],
            name="fk_agent_trace_tenant_ticket",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_agent_execution_traces_tenant_id",
        "agent_execution_traces",
        ["tenant_id"],
        unique=False,
    )
    op.create_index(
        "ix_agent_execution_traces_tenant_ticket_status",
        "agent_execution_traces",
        ["tenant_id", "ticket_id", "status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_agent_execution_traces_tenant_ticket_status",
        table_name="agent_execution_traces",
    )
    op.drop_index(
        "ix_agent_execution_traces_tenant_id",
        table_name="agent_execution_traces",
    )
    op.drop_table("agent_execution_traces")
    op.drop_index(
        "ix_ticket_triage_results_tenant_ticket_created",
        table_name="ticket_triage_results",
    )
    op.drop_index(
        "ix_ticket_triage_results_tenant_id",
        table_name="ticket_triage_results",
    )
    op.drop_table("ticket_triage_results")
