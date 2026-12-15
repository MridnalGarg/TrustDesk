from uuid import uuid4
from datetime import datetime, timezone

from app.schemas.response import ResponseModelOutput
from app.services.evidence_validation_service import EvidenceValidationService
from app.schemas.response import ResponseDraftSummary


class FakeKnowledgeResult:
    def __init__(self, document_id=None, chunk_id=None, content="Orders may be cancelled before dispatch.") -> None:
        self.document_id = document_id or uuid4()
        self.chunk_id = chunk_id or uuid4()
        self.content = content


def test_draft_summary_accepts_database_alias_and_serializes_draft_id() -> None:
    now = datetime.now(timezone.utc)
    summary = ResponseDraftSummary(
        id=uuid4(),
        ticket_id=uuid4(),
        status="draft",
        response_status="ready_for_review",
        escalation_recommended=False,
        created_at=now,
        updated_at=now,
    )

    assert summary.model_dump()["draft_id"] == summary.draft_id


def test_invalid_citation_is_removed_and_missing_evidence_abstains() -> None:
    output = ResponseModelOutput(
        draft_text="The order is cancelled.",
        response_status="ready_for_review",
        missing_information=[],
        escalation_recommended=False,
        escalation_reasons=[],
        reasoning_summary="The draft uses the ticket context.",
        citations=[],
    )

    validated, warnings = EvidenceValidationService().validate(
        output=output,
        knowledge_results=[],
        triage={
            "category": "refund_and_cancellation",
            "decision_confidence": "low",
            "escalation_required": False,
        },
        ticket={"order_id": None},
    )

    assert validated.response_status in {
        "needs_clarification",
        "escalation_required",
    }
    assert warnings


def test_citation_excerpt_must_exist_in_chunk() -> None:
    document_id = uuid4()
    chunk_id = uuid4()
    result = FakeKnowledgeResult(document_id=document_id, chunk_id=chunk_id)
    output = ResponseModelOutput(
        draft_text="The policy allows cancellation.",
        response_status="ready_for_review",
        missing_information=[],
        escalation_recommended=False,
        escalation_reasons=[],
        reasoning_summary="The policy supports the draft.",
        citations=[
            {
                "document_id": str(document_id),
                "chunk_id": str(chunk_id),
                "claim": "Cancellation policy",
                "excerpt": "This exact passage was not retrieved.",
                "file_name": "policy.pdf",
                "page_number": 1,
                "section_title": "Cancellation",
                "relevance_score": 0.01,
            }
        ],
    )

    validated, warnings = EvidenceValidationService().validate(
        output=output,
        knowledge_results=[result],
        triage=None,
        ticket={"order_id": None},
    )

    assert validated.citations == []
    assert warnings

