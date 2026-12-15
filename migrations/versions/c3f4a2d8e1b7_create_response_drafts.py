"""create response drafts and citations

Revision ID: c3f4a2d8e1b7
Revises: bc51d2e8a40f
Create Date: 2026-12-15

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "c3f4a2d8e1b7"
down_revision: Union[str, Sequence[str], None] = "bc51d2e8a40f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_ticket_triage_tenant_id",
        "ticket_triage_results",
        ["tenant_id", "id"],
    )
    op.create_table(
        "response_drafts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ticket_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("triage_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("parent_draft_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("draft_text", sa.Text(), nullable=False),
        sa.Column("edited_draft_text", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("response_status", sa.String(length=30), nullable=False),
        sa.Column("missing_information", sa.JSON(), nullable=False),
        sa.Column("escalation_recommended", sa.Boolean(), nullable=False),
        sa.Column("escalation_reasons", sa.JSON(), nullable=False),
        sa.Column("reasoning_summary", sa.Text(), nullable=False),
        sa.Column("tone", sa.String(length=30), nullable=False),
        sa.Column("model_name", sa.String(length=255), nullable=False),
        sa.Column("model_version", sa.String(length=255), nullable=False),
        sa.Column("prompt_version", sa.String(length=100), nullable=False),
        sa.Column("context_hash", sa.String(length=64), nullable=True),
        sa.Column("approved_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("rejected_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('draft', 'approved', 'rejected', 'superseded')", name="ck_response_drafts_status"),
        sa.CheckConstraint("response_status IN ('ready_for_review', 'needs_clarification', 'escalation_required')", name="ck_response_drafts_response_status"),
        sa.ForeignKeyConstraint(["tenant_id", "ticket_id"], ["tickets.tenant_id", "tickets.id"], name="fk_response_draft_tenant_ticket"),
        sa.ForeignKeyConstraint(["tenant_id", "triage_id"], ["ticket_triage_results.tenant_id", "ticket_triage_results.id"], name="fk_response_draft_tenant_triage"),
        sa.ForeignKeyConstraint(["tenant_id", "parent_draft_id"], ["response_drafts.tenant_id", "response_drafts.id"], name="fk_response_draft_tenant_parent"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "id", name="uq_response_draft_tenant_id"),
    )
    op.create_index("ix_response_drafts_tenant_status_created", "response_drafts", ["tenant_id", "status", "created_at"], unique=False)
    op.create_index("ix_response_drafts_tenant_ticket_created", "response_drafts", ["tenant_id", "ticket_id", "created_at"], unique=False)
    op.create_index(op.f("ix_response_drafts_tenant_id"), "response_drafts", ["tenant_id"], unique=False)

    op.create_table(
        "response_draft_citations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("draft_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("chunk_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("claim", sa.Text(), nullable=True),
        sa.Column("excerpt", sa.Text(), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("section_title", sa.String(length=500), nullable=True),
        sa.Column("relevance_score", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id", "draft_id"], ["response_drafts.tenant_id", "response_drafts.id"], name="fk_response_citation_tenant_draft"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_response_draft_citations_tenant_draft", "response_draft_citations", ["tenant_id", "draft_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_response_draft_citations_tenant_draft", table_name="response_draft_citations")
    op.drop_table("response_draft_citations")
    op.drop_index(op.f("ix_response_drafts_tenant_id"), table_name="response_drafts")
    op.drop_index("ix_response_drafts_tenant_ticket_created", table_name="response_drafts")
    op.drop_index("ix_response_drafts_tenant_status_created", table_name="response_drafts")
    op.drop_table("response_drafts")
    op.drop_constraint(
        "uq_ticket_triage_tenant_id",
        "ticket_triage_results",
        type_="unique",
    )
