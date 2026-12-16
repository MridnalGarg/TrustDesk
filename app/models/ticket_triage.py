import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKeyConstraint, Index, JSON, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class TicketTriageResult(Base):
    __tablename__ = "ticket_triage_results"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "ticket_id"],
            ["tickets.tenant_id", "tickets.id"],
            name="fk_ticket_triage_tenant_ticket",
        ),
        Index(
            "ix_ticket_triage_results_tenant_ticket_created",
            "tenant_id",
            "ticket_id",
            "created_at",
        ),
        UniqueConstraint("tenant_id", "id", name="uq_ticket_triage_tenant_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    intent: Mapped[str] = mapped_column(String(50), nullable=False)
    model_priority: Mapped[str] = mapped_column(String(20), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), nullable=False)
    sentiment: Mapped[str] = mapped_column(String(20), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    escalation_required: Mapped[bool] = mapped_column(Boolean, nullable=False)
    escalation_reasons: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    model_confidence: Mapped[dict[str, object]] = mapped_column(
        "confidence_scores",
        JSON,
        nullable=False,
    )
    evidence_strength: Mapped[dict[str, object] | None] = mapped_column(
        JSON,
        nullable=True,
    )
    decision_confidence: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
    )
    evidence: Mapped[list[dict[str, object]]] = mapped_column(JSON, nullable=False)
    model_name: Mapped[str] = mapped_column(String(255), nullable=False)
    model_version: Mapped[str] = mapped_column(String(255), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
