from uuid import UUID

from app.schemas.response import ResponseModelOutput


SENSITIVE_CATEGORIES = {
    "refund_and_cancellation",
    "payment_and_billing",
    "account_and_authentication",
}


class EvidenceValidationService:
    def validate(
        self,
        *,
        output: ResponseModelOutput,
        knowledge_results: list[object],
        triage: dict[str, object] | None,
        ticket: dict[str, object],
    ) -> tuple[ResponseModelOutput, list[str]]:
        warnings: list[str] = []
        chunk_by_id = {
            str(result.chunk_id): result
            for result in knowledge_results
        }
        valid_citations = []

        for citation in output.citations:
            result = chunk_by_id.get(str(citation.chunk_id))
            if result is None:
                warnings.append("A model citation referenced an unavailable knowledge chunk.")
                continue
            if str(result.document_id) != str(citation.document_id):
                warnings.append("A model citation referenced mismatched document metadata.")
                continue
            if citation.excerpt not in str(result.content):
                warnings.append("A model citation excerpt was not found in the source chunk.")
                continue
            valid_citations.append(citation)

        output.citations = valid_citations

        triage_escalation = bool(triage and triage.get("escalation_required"))
        triage_decision = triage.get("decision_confidence") if triage else None
        triage_category = triage.get("category") if triage else None

        if triage_escalation or triage_category in SENSITIVE_CATEGORIES:
            if output.response_status == "ready_for_review":
                output.response_status = "escalation_required"
            output.escalation_recommended = True
            reason = "Existing triage result requires sensitive-case review."
            if reason not in output.escalation_reasons:
                output.escalation_reasons.append(reason)

        if triage_decision == "low" and output.response_status == "ready_for_review":
            output.response_status = "needs_clarification"
            output.missing_information.append("Low-confidence triage information requires clarification.")

        if not output.citations and output.response_status == "ready_for_review":
            if triage_category in SENSITIVE_CATEGORIES:
                output.response_status = "escalation_required"
                output.escalation_recommended = True
            else:
                output.response_status = "needs_clarification"

        if not knowledge_results:
            warnings.append("No tenant knowledge passages were retrieved.")
            if output.response_status == "ready_for_review":
                output.response_status = "needs_clarification"

        return output, warnings
