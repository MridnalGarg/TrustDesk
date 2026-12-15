from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_db, get_current_membership
from app.models.tenant_membership import TenantMembership
from app.repositories.response_repository import ResponseRepository
from app.schemas.response import (
    ResponseCitationResponse,
    ResponseDraftApproveRequest,
    ResponseDraftRejectRequest,
    ResponseDraftResponse,
)
from sqlalchemy.orm import Session


router = APIRouter()


def _response_draft(draft) -> ResponseDraftResponse:
    return ResponseDraftResponse(
        id=draft.id,
        tenant_id=draft.tenant_id,
        ticket_id=draft.ticket_id,
        triage_id=draft.triage_id,
        parent_draft_id=draft.parent_draft_id,
        status=draft.status,
        response_status=draft.response_status,
        draft_text=draft.draft_text,
        edited_draft_text=draft.edited_draft_text,
        missing_information=draft.missing_information,
        escalation_recommended=draft.escalation_recommended,
        escalation_reasons=draft.escalation_reasons,
        reasoning_summary=draft.reasoning_summary,
        citations=[
            ResponseCitationResponse(
                id=citation.id,
                document_id=citation.document_id,
                chunk_id=citation.chunk_id,
                claim=citation.claim,
                excerpt=citation.excerpt,
                file_name=citation.file_name,
                page_number=citation.page_number,
                section_title=citation.section_title,
                relevance_score=citation.relevance_score,
            )
            for citation in draft.citations
        ],
        tone=draft.tone,
        model_name=draft.model_name,
        model_version=draft.model_version,
        prompt_version=draft.prompt_version,
        approved_by_user_id=draft.approved_by_user_id,
        rejected_by_user_id=draft.rejected_by_user_id,
        approved_at=draft.approved_at,
        rejected_at=draft.rejected_at,
        rejection_reason=draft.rejection_reason,
        created_at=draft.created_at,
        updated_at=draft.updated_at,
    )


@router.get("/{draft_id}", response_model=ResponseDraftResponse)
def get_response_draft(
    draft_id: UUID,
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    draft = ResponseRepository(db).get_by_id(membership.tenant_id, draft_id)
    if draft is None:
        raise HTTPException(status_code=404, detail="Response draft not found")
    return _response_draft(draft)


@router.post("/{draft_id}/approve", response_model=ResponseDraftResponse)
def approve_response_draft(
    draft_id: UUID,
    payload: ResponseDraftApproveRequest,
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    repository = ResponseRepository(db)
    draft = repository.get_by_id(membership.tenant_id, draft_id)
    if draft is None:
        raise HTTPException(status_code=404, detail="Response draft not found")
    if draft.status != "draft":
        raise HTTPException(status_code=409, detail="Only draft responses can be approved")
    if payload.edited_draft_text is not None and not payload.edited_draft_text.strip():
        raise HTTPException(status_code=400, detail="Edited draft text cannot be empty")

    draft = repository.approve(
        draft,
        user_id=membership.user_id,
        edited_draft_text=payload.edited_draft_text,
    )
    return _response_draft(draft)


@router.post("/{draft_id}/reject", response_model=ResponseDraftResponse)
def reject_response_draft(
    draft_id: UUID,
    payload: ResponseDraftRejectRequest,
    db: Session = Depends(get_db),
    membership: TenantMembership = Depends(get_current_membership),
):
    repository = ResponseRepository(db)
    draft = repository.get_by_id(membership.tenant_id, draft_id)
    if draft is None:
        raise HTTPException(status_code=404, detail="Response draft not found")
    if draft.status != "draft":
        raise HTTPException(status_code=409, detail="Only draft responses can be rejected")

    draft = repository.reject(
        draft,
        user_id=membership.user_id,
        reason=payload.reason,
    )
    return _response_draft(draft)
