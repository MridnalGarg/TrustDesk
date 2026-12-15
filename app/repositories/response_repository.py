from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.response_draft import ResponseDraft
from app.models.response_draft_citation import ResponseDraftCitation


class ResponseRepository:
    def __init__(self, db: Session):
        self.db = db

    def create_draft(
        self,
        draft: ResponseDraft,
        citations: list[ResponseDraftCitation],
    ) -> ResponseDraft:
        previous = (
            self.db.scalars(
                select(ResponseDraft).where(
                    ResponseDraft.tenant_id == draft.tenant_id,
                    ResponseDraft.ticket_id == draft.ticket_id,
                    ResponseDraft.status == "draft",
                )
            ).all()
        )
        for old_draft in previous:
            old_draft.status = "superseded"
            old_draft.updated_at = datetime.now(timezone.utc)
        self.db.add(draft)
        for citation in citations:
            self.db.add(citation)
        self.db.commit()
        self.db.refresh(draft)
        return draft

    def get_by_id(self, tenant_id: UUID, draft_id: UUID) -> ResponseDraft | None:
        statement = select(ResponseDraft).where(
            ResponseDraft.tenant_id == tenant_id,
            ResponseDraft.id == draft_id,
        )
        return self.db.scalar(statement)

    def get_for_ticket(
        self,
        tenant_id: UUID,
        ticket_id: UUID,
        *,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[ResponseDraft]:
        statement = select(ResponseDraft).where(
            ResponseDraft.tenant_id == tenant_id,
            ResponseDraft.ticket_id == ticket_id,
        )
        if status is not None:
            statement = statement.where(ResponseDraft.status == status)
        statement = (
            statement.order_by(ResponseDraft.created_at.desc(), ResponseDraft.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(statement).all())

    def approve(
        self,
        draft: ResponseDraft,
        *,
        user_id: UUID,
        edited_draft_text: str | None,
    ) -> ResponseDraft:
        draft.status = "approved"
        draft.approved_by_user_id = user_id
        draft.approved_at = datetime.now(timezone.utc)
        draft.updated_at = datetime.now(timezone.utc)
        if edited_draft_text is not None:
            draft.edited_draft_text = edited_draft_text
        self.db.commit()
        self.db.refresh(draft)
        return draft

    def reject(
        self,
        draft: ResponseDraft,
        *,
        user_id: UUID,
        reason: str,
    ) -> ResponseDraft:
        draft.status = "rejected"
        draft.rejected_by_user_id = user_id
        draft.rejected_at = datetime.now(timezone.utc)
        draft.rejection_reason = reason
        draft.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(draft)
        return draft
