from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


ResponseStatus = Literal[
    "ready_for_review",
    "needs_clarification",
    "escalation_required",
]
DraftStatus = Literal["draft", "approved", "rejected", "superseded"]


class ResponseDraftGenerateRequest(BaseModel):
    tone: Literal["professional", "empathetic", "concise"] = "professional"
    revision_instructions: str | None = Field(default=None, max_length=1000)
    regeneration_reason: Literal[
        "new_customer_message",
        "ticket_context_changed",
        "new_knowledge",
        "draft_rejected",
        "agent_requested",
    ] = "agent_requested"


class ResponseCitationModel(BaseModel):
    document_id: UUID
    chunk_id: UUID
    claim: str | None = None
    excerpt: str = Field(min_length=1, max_length=2000)
    file_name: str = Field(min_length=1, max_length=255)
    page_number: int | None = Field(default=None, ge=1)
    section_title: str | None = Field(default=None, max_length=500)
    relevance_score: float = Field(ge=0)


class ResponseModelOutput(BaseModel):
    draft_text: str = Field(min_length=1, max_length=12000)
    response_status: ResponseStatus
    missing_information: list[str] = Field(default_factory=list, max_length=30)
    escalation_recommended: bool = False
    escalation_reasons: list[str] = Field(default_factory=list, max_length=30)
    reasoning_summary: str = Field(min_length=1, max_length=2000)
    citations: list[ResponseCitationModel] = Field(default_factory=list, max_length=20)


class ResponseCitationResponse(BaseModel):
    citation_id: UUID = Field(validation_alias="id")
    document_id: UUID
    chunk_id: UUID
    claim: str | None
    excerpt: str
    file_name: str
    page_number: int | None
    section_title: str | None
    relevance_score: float

    model_config = ConfigDict(from_attributes=True)


class ResponseDraftResponse(BaseModel):
    draft_id: UUID = Field(validation_alias="id")
    ticket_id: UUID
    tenant_id: UUID
    triage_id: UUID | None
    parent_draft_id: UUID | None
    status: DraftStatus
    response_status: ResponseStatus
    draft_text: str
    edited_draft_text: str | None
    missing_information: list[str]
    escalation_recommended: bool
    escalation_reasons: list[str]
    reasoning_summary: str
    citations: list[ResponseCitationResponse]
    tone: str
    model_name: str
    model_version: str
    prompt_version: str
    approved_by_user_id: UUID | None
    rejected_by_user_id: UUID | None
    approved_at: datetime | None
    rejected_at: datetime | None
    rejection_reason: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ResponseDraftSummary(BaseModel):
    draft_id: UUID = Field(validation_alias="id")
    ticket_id: UUID
    status: DraftStatus
    response_status: ResponseStatus
    escalation_recommended: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ResponseDraftApproveRequest(BaseModel):
    edited_draft_text: str | None = Field(default=None, max_length=12000)


class ResponseDraftRejectRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)
    request_regeneration: bool = False
