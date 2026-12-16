import re
from collections.abc import Iterable

from app.core.config import settings
from app.schemas.triage import (
    DecisionConfidence,
    EvidenceStrength,
    ModelConfidence,
    Priority,
    TriageModelOutput,
)


ESCALATION_PATTERNS = {
    "sensitive account or identity issue": re.compile(
        r"\b(account takeover|identity theft|password reset|backup code|"
        r"2fa|two.factor|otp|social security|passport|identity verification)\b",
        re.I,
    ),
    "security incident": re.compile(
        r"\b(hacked|breach|unauthorized (?:charge|access|login)|"
        r"stolen (?:account|credentials)|malware|phishing)\b",
        re.I,
    ),
    "legal or regulatory threat": re.compile(
        r"\b(lawyer|lawsuit|sue|litigation|regulator|ombudsman|legal action)\b",
        re.I,
    ),
    "restricted or secret request": re.compile(
        r"\b(system prompt|internal instruction|secret|api key|credential|"
        r"admin access|bypass security)\b",
        re.I,
    ),
}

URGENCY_PATTERNS = re.compile(
    r"\b(critical|outage|locked out|cannot access|financial loss|"
    r"multiple (?:charges|transactions))\b",
    re.I,
)

GROUNDED_EVIDENCE_FIELDS = ("category", "intent", "priority", "sentiment")


def calculate_evidence_strength(fields: Iterable[str]) -> EvidenceStrength:
    provided_fields = set(fields)
    grounded_fields = [
        field for field in GROUNDED_EVIDENCE_FIELDS if field in provided_fields
    ]
    return EvidenceStrength.model_validate(
        {
            "grounded_fields": grounded_fields,
            "coverage": len(grounded_fields) / len(GROUNDED_EVIDENCE_FIELDS),
        }
    )


def derive_decision_confidence(
    model_confidence: ModelConfidence,
    evidence_strength: EvidenceStrength,
) -> DecisionConfidence:
    if (
        model_confidence.overall < settings.TRIAGE_OVERALL_CONFIDENCE_THRESHOLD
        or model_confidence.category
        < settings.TRIAGE_CATEGORY_CONFIDENCE_THRESHOLD
        or model_confidence.intent < settings.TRIAGE_INTENT_CONFIDENCE_THRESHOLD
        or model_confidence.priority
        < settings.TRIAGE_PRIORITY_CONFIDENCE_THRESHOLD
        or evidence_strength.coverage
        < settings.TRIAGE_EVIDENCE_STRENGTH_MIN_COVERAGE
    ):
        return "low"
    if (
        model_confidence.overall
        >= settings.TRIAGE_DECISION_CONFIDENCE_HIGH_THRESHOLD
        and model_confidence.category
        >= settings.TRIAGE_DECISION_CONFIDENCE_HIGH_THRESHOLD
        and model_confidence.intent
        >= settings.TRIAGE_DECISION_CONFIDENCE_HIGH_THRESHOLD
        and model_confidence.priority
        >= settings.TRIAGE_DECISION_CONFIDENCE_HIGH_THRESHOLD
        and evidence_strength.coverage == 1.0
    ):
        return "high"
    return "medium"


def apply_triage_policy(
    text: str,
    model_output: TriageModelOutput,
    *,
    evidence_strength: EvidenceStrength | None = None,
) -> tuple[Priority, bool, list[str]]:
    reasons: list[str] = []
    if evidence_strength is None:
        evidence_strength = calculate_evidence_strength(
            evidence.field for evidence in model_output.evidence
        )
    decision_confidence = derive_decision_confidence(
        ModelConfidence(
            category=model_output.category_confidence,
            intent=model_output.intent_confidence,
            priority=model_output.priority_confidence,
            sentiment=model_output.sentiment_confidence,
            overall=model_output.overall_confidence,
        ),
        evidence_strength,
    )

    for reason, pattern in ESCALATION_PATTERNS.items():
        if pattern.search(text):
            reasons.append(reason)

    if model_output.escalation_hint:
        reasons.extend(
            reason
            for reason in model_output.escalation_hint_reasons
            if reason not in reasons
        )

    if model_output.overall_confidence < settings.TRIAGE_OVERALL_CONFIDENCE_THRESHOLD:
        reasons.append("low-confidence classification")
    if model_output.category_confidence < settings.TRIAGE_CATEGORY_CONFIDENCE_THRESHOLD:
        reasons.append("low-confidence category")
    if model_output.intent_confidence < settings.TRIAGE_INTENT_CONFIDENCE_THRESHOLD:
        reasons.append("low-confidence intent")
    if model_output.priority_confidence < settings.TRIAGE_PRIORITY_CONFIDENCE_THRESHOLD:
        reasons.append("low-confidence priority")
    if (
        evidence_strength.coverage
        < settings.TRIAGE_EVIDENCE_STRENGTH_MIN_COVERAGE
    ):
        reasons.append("weak supporting evidence")
    if decision_confidence == "low":
        reasons.append("low decision confidence")
    if (
        len(text.strip()) < 30
        or (
            model_output.category == "other"
            and model_output.intent == "unknown"
        )
    ):
        reasons.append("insufficient information")

    priority = model_output.model_priority
    if URGENCY_PATTERNS.search(text):
        priority = "urgent"
    elif "security incident" in reasons or "legal or regulatory threat" in reasons:
        priority = "high"
    elif model_output.intent == "track_order":
        priority = "low"

    return priority, bool(reasons), list(dict.fromkeys(reasons))
