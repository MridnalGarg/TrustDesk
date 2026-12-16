import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKeyConstraint, Index, JSON, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.response_draft_citation import ResponseDraftCitation


class ResponseDraft(Base):
    __tablename__ = "response_drafts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "ticket_id"],
            ["tickets.tenant_id", "tickets.id"],
            name="fk_response_draft_tenant_ticket",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "triage_id"],
            ["ticket_triage_results.tenant_id", "ticket_triage_results.id"],
            name="fk_response_draft_tenant_triage",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "parent_draft_id"],
            ["response_drafts.tenant_id", "response_drafts.id"],
            name="fk_response_draft_tenant_parent",
        ),
        CheckConstraint(
            "status IN ('draft', 'approved', 'rejected', 'superseded')",
            name="ck_response_drafts_status",
        ),
        CheckConstraint(
            "response_status IN ('ready_for_review', 'needs_clarification', 'escalation_required')",
            name="ck_response_drafts_response_status",
        ),
        Index(
            "ix_response_drafts_tenant_ticket_created",
            "tenant_id",
            "ticket_id",
            "created_at",
        ),
        Index(
            "ix_response_drafts_tenant_status_created",
            "tenant_id",
            "status",
            "created_at",
        ),
        UniqueConstraint("tenant_id", "id", name="uq_response_draft_tenant_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    ticket_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    triage_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    parent_draft_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    draft_text: Mapped[str] = mapped_column(Text, nullable=False)
    edited_draft_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    response_status: Mapped[str] = mapped_column(String(30), nullable=False)
    missing_information: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    escalation_recommended: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    escalation_reasons: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    reasoning_summary: Mapped[str] = mapped_column(Text, nullable=False)
    tone: Mapped[str] = mapped_column(String(30), nullable=False, default="professional")
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    model_version: Mapped[str] = mapped_column(String(255), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(100), nullable=False)
    context_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    rejected_by_user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    citations: Mapped[list["ResponseDraftCitation"]] = relationship(
        "ResponseDraftCitation",
        back_populates="draft",
        cascade="all, delete-orphan",
    )
