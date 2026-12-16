import time
from datetime import datetime, timezone
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.agent_execution_trace import AgentExecutionTrace
from app.models.ticket_triage import TicketTriageResult
from app.repositories.ticket_repository import TicketRepository
from app.repositories.triage_repository import TriageRepository
from app.schemas.triage import (
    EvidenceStrength,
    ModelConfidence,
    TriageModelOutput,
    TriageResponse,
)
from app.services.llm_adapter import LLMAdapter, LLMAdapterError, OpenAICompatibleAdapter
from app.services.triage_policy import (
    apply_triage_policy,
    calculate_evidence_strength,
    derive_decision_confidence,
)
from app.services.triage_prompt import build_triage_prompt


def _validation_error_details(error: ValidationError) -> list[dict[str, str]]:
    details = []
    for item in error.errors(include_input=False)[:8]:
        path = ".".join(str(part) for part in item["loc"]) or "$"
        details.append(
            {
                "path": path,
                "type": str(item["type"]),
            }
        )
    return details


class TriageUnavailableError(RuntimeError):
    def __init__(self, message: str, *, code: str = "provider_error"):
        super().__init__(message)
        self.code = code


class TicketTriageService:
    def __init__(
        self,
        db: Session,
        adapter: LLMAdapter | None = None,
    ):
        self.db = db
        self.ticket_repository = TicketRepository(db)
        self.triage_repository = TriageRepository(db)
        self.adapter = adapter or OpenAICompatibleAdapter()

    def get_latest(
        self,
        tenant_id: UUID,
        ticket_id: UUID,
    ) -> TicketTriageResult | None:
        if self.ticket_repository.get_by_id(tenant_id, ticket_id) is None:
            return None
        return self.triage_repository.get_latest(tenant_id, ticket_id)

    def triage(
        self,
        tenant_id: UUID,
        ticket_id: UUID,
        *,
        membership_user_id: UUID | None = None,
    ) -> TicketTriageResult:
        ticket = self.ticket_repository.get_by_id(tenant_id, ticket_id)
        if ticket is None:
            raise LookupError("Ticket not found")

        activities = self.ticket_repository.get_activities(tenant_id, ticket_id)
        system_prompt, user_prompt = build_triage_prompt(
            ticket_id=ticket.id,
            subject=ticket.subject,
            body=ticket.body,
            activities=activities,
        )

        source_text = "\n".join(
            value
            for value in [
                ticket.subject,
                ticket.body,
                *[
                    str(activity.content)
                    for activity in activities
                    if activity.activity_type == "message" and activity.content
                ],
            ]
        )

        trace = AgentExecutionTrace(
            tenant_id=tenant_id,
            ticket_id=ticket_id,
            agent_type="ticket_triage",
            status="running",
            model_name=settings.LLM_MODEL_NAME,
            model_version=settings.LLM_MODEL_VERSION,
            prompt_version=settings.TRIAGE_PROMPT_VERSION,
            attempt_count=1,
            request_metadata={
                "ticket_chars": len(user_prompt),
                "prompt_version": settings.TRIAGE_PROMPT_VERSION,
            },
        )
        self.triage_repository.create_trace(trace)

        started = time.monotonic()
        last_error = "model_output_invalid"
        attempt_count = 0
        model_output: TriageModelOutput | None = None
        validation_error_details: list[dict[str, str]] | None = None
        validation_feedback: str | None = None

        for attempt in range(settings.LLM_MAX_RETRIES + 1):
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
                model_output = TriageModelOutput.model_validate_json(raw_output)
                valid_evidence = []
                for evidence in model_output.evidence:
                    excerpt = evidence.excerpt
                    if excerpt in source_text:
                        valid_evidence.append(evidence)
                    else:
                        continue
                model_output.evidence = valid_evidence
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

        if model_output is None:
            self.triage_repository.complete_trace(
                trace,
                status="failed",
                latency_ms=latency_ms,
                attempt_count=attempt_count,
                error_code=last_error,
                response_metadata=(
                    {"validation_errors": validation_error_details}
                    if validation_error_details
                    else None
                ),
            )
            if not settings.LLM_API_KEY:
                raise TriageUnavailableError(
                    "LLM_API_KEY is not configured",
                    code="llm_api_key_missing",
                )
            raise TriageUnavailableError(
                "Triage could not be completed",
                code=last_error,
            )

        evidence_strength = calculate_evidence_strength(
            evidence.field for evidence in model_output.evidence
        )
        model_confidence = ModelConfidence(
            category=model_output.category_confidence,
            intent=model_output.intent_confidence,
            priority=model_output.priority_confidence,
            sentiment=model_output.sentiment_confidence,
            overall=model_output.overall_confidence,
        )
        decision_confidence = derive_decision_confidence(
            model_confidence,
            evidence_strength,
        )
        priority, escalation_required, escalation_reasons = apply_triage_policy(
            source_text,
            model_output,
            evidence_strength=evidence_strength,
        )

        result = TicketTriageResult(
            tenant_id=tenant_id,
            ticket_id=ticket_id,
            category=model_output.category,
            intent=model_output.intent,
            model_priority=model_output.model_priority,
            priority=priority,
            sentiment=model_output.sentiment,
            summary=model_output.summary,
            escalation_required=escalation_required,
            escalation_reasons=escalation_reasons,
            model_confidence=model_confidence.model_dump(mode="json"),
            evidence_strength=evidence_strength.model_dump(mode="json"),
            decision_confidence=decision_confidence,
            evidence=[
                evidence.model_dump(mode="json")
                for evidence in model_output.evidence
            ],
            model_name=settings.LLM_MODEL_NAME,
            model_version=settings.LLM_MODEL_VERSION,
            prompt_version=settings.TRIAGE_PROMPT_VERSION,
            status="succeeded",
        )
        result = self.triage_repository.create_result(result)

        self.triage_repository.complete_trace(
            trace,
            status="succeeded",
            latency_ms=latency_ms,
            attempt_count=attempt_count,
            error_code=None,
            response_metadata={
                "category": model_output.category,
                "escalation_required": escalation_required,
            },
        )
        return result
