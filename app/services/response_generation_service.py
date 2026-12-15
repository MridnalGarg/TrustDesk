import time
from datetime import datetime, timezone
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.agent_execution_trace import AgentExecutionTrace
from app.models.response_draft import ResponseDraft
from app.models.response_draft_citation import ResponseDraftCitation
from app.repositories.response_repository import ResponseRepository
from app.repositories.ticket_repository import TicketRepository
from app.schemas.response import (
    ResponseDraftGenerateRequest,
    ResponseModelOutput,
)
from app.services.evidence_validation_service import EvidenceValidationService
from app.services.llm_adapter import LLMAdapter, LLMAdapterError, OpenAICompatibleAdapter
from app.services.response_context_service import ResponseContextService
from app.services.response_prompt import build_response_prompt


def _validation_error_details(error: ValidationError) -> list[dict[str, str]]:
    details = []
    for item in error.errors(include_input=False)[:8]:
        path = ".".join(str(part) for part in item["loc"]) or "$"
        details.append({"path": path, "type": str(item["type"])})
    return details


class ResponseUnavailableError(RuntimeError):
    def __init__(self, message: str, *, code: str = "provider_error"):
        super().__init__(message)
        self.code = code


class ResponseGenerationService:
    def __init__(self, db: Session, adapter: LLMAdapter | None = None):
        self.db = db
        self.ticket_repository = TicketRepository(db)
        self.context_service = ResponseContextService(db)
        self.repository = ResponseRepository(db)
        self.evidence_validator = EvidenceValidationService()
        self.adapter = adapter or OpenAICompatibleAdapter()

    def generate(
        self,
        tenant_id: UUID,
        ticket_id: UUID,
        payload: ResponseDraftGenerateRequest,
        *,
        membership_user_id: UUID,
    ) -> ResponseDraft:
        ticket, context = self.context_service.build(tenant_id, ticket_id)
        if ticket is None or context is None:
            raise LookupError("Ticket not found")

        latest_drafts = self.repository.get_for_ticket(
            tenant_id,
            ticket_id,
            limit=1,
        )
        parent_draft_id = latest_drafts[0].id if latest_drafts else None

        system_prompt, user_prompt = build_response_prompt(
            ticket_id=ticket_id,
            tone=payload.tone,
            revision_instructions=payload.revision_instructions,
            context=context.data,
        )

        trace = AgentExecutionTrace(
            tenant_id=tenant_id,
            ticket_id=ticket_id,
            agent_type="response_generation",
            status="running",
            model_name=settings.LLM_MODEL_NAME,
            model_version=settings.LLM_MODEL_VERSION,
            prompt_version=settings.RESPONSE_PROMPT_VERSION,
            attempt_count=1,
            request_metadata={
                "ticket_chars": len(user_prompt),
                "knowledge_chunk_count": len(context.knowledge_results),
                "prompt_version": settings.RESPONSE_PROMPT_VERSION,
                "regeneration_reason": payload.regeneration_reason,
            },
        )
        self.db.add(trace)
        self.db.commit()

        started = time.monotonic()
        last_error = "model_output_invalid"
        attempt_count = 0
        output: ResponseModelOutput | None = None
        validation_error_details: list[dict[str, str]] | None = None
        validation_feedback: str | None = None

        for attempt in range(settings.RESPONSE_GENERATION_MAX_RETRIES + 1):
            attempt_count = attempt + 1
            attempt_system_prompt = system_prompt
            if validation_feedback:
                attempt_system_prompt = (
                    f"{system_prompt}\n"
                    "Your previous response failed schema validation. Correct these "
                    "issues and return only the corrected JSON object: "
                    f"{validation_feedback}"
                )
            try:
                raw_output = self.adapter.generate_structured(
                    attempt_system_prompt,
                    user_prompt,
                )
                output = ResponseModelOutput.model_validate_json(raw_output)
                break
            except LLMAdapterError as error:
                last_error = error.code
                validation_error_details = None
                validation_feedback = None
            except ValidationError as error:
                last_error = "model_output_invalid"
                validation_error_details = _validation_error_details(error)
                validation_feedback = "; ".join(
                    f"{item['path']} ({item['type']})"
                    for item in validation_error_details
                )
            except ValueError:
                last_error = "model_output_invalid"
                validation_error_details = [{"path": "$", "type": "invalid_json"}]
                validation_feedback = "$ (invalid_json)"

        latency_ms = int((time.monotonic() - started) * 1000)

        if output is None:
            trace.status = "failed"
            trace.completed_at = datetime.now(timezone.utc)
            trace.latency_ms = latency_ms
            trace.attempt_count = attempt_count
            trace.error_code = last_error
            trace.response_metadata = (
                {"validation_errors": validation_error_details}
                if validation_error_details
                else None
            )
            self.db.commit()
            if not settings.LLM_API_KEY:
                raise ResponseUnavailableError(
                    "LLM_API_KEY is not configured",
                    code="llm_api_key_missing",
                )
            raise ResponseUnavailableError(
                "Response draft could not be generated",
                code=last_error,
            )

        triage_context = context.data.get("triage")
        triage = triage_context if isinstance(triage_context, dict) else None
        ticket_context = context.data["ticket"]
        output, warnings = self.evidence_validator.validate(
            output=output,
            knowledge_results=context.knowledge_results,
            triage=triage,
            ticket=ticket_context if isinstance(ticket_context, dict) else {},
        )

        draft = ResponseDraft(
            tenant_id=tenant_id,
            ticket_id=ticket_id,
            triage_id=context.triage_id,
            parent_draft_id=parent_draft_id,
            draft_text=output.draft_text,
            status="draft",
            response_status=output.response_status,
            missing_information=output.missing_information,
            escalation_recommended=output.escalation_recommended,
            escalation_reasons=output.escalation_reasons,
            reasoning_summary=output.reasoning_summary,
            tone=payload.tone,
            model_name=settings.LLM_MODEL_NAME,
            model_version=settings.LLM_MODEL_VERSION,
            prompt_version=settings.RESPONSE_PROMPT_VERSION,
            context_hash=context.context_hash,
        )

        chunk_by_id = {
            str(result.chunk_id): result
            for result in context.knowledge_results
        }
        citations = []
        for citation in output.citations:
            result = chunk_by_id[str(citation.chunk_id)]
            citations.append(
                ResponseDraftCitation(
                    tenant_id=tenant_id,
                    draft=draft,
                    document_id=result.document_id,
                    chunk_id=result.chunk_id,
                    claim=citation.claim,
                    excerpt=citation.excerpt,
                    file_name=result.file_name,
                    page_number=result.page_number,
                    section_title=result.section_title,
                    relevance_score=float(result.relevance_score),
                )
            )

        draft = self.repository.create_draft(draft, citations)

        trace.status = "succeeded"
        trace.completed_at = datetime.now(timezone.utc)
        trace.latency_ms = latency_ms
        trace.attempt_count = attempt_count
        trace.error_code = None
        trace.response_metadata = {
            "draft_id": str(draft.id),
            "citation_count": len(citations),
            "response_status": draft.response_status,
            "evidence_warnings": warnings[:20],
        }
        self.db.commit()
        return draft
