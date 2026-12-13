from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


Category = Literal[
    "order_and_delivery",
    "refund_and_cancellation",
    "payment_and_billing",
    "product_issue",
    "account_and_authentication",
    "technical_support",
    "general_inquiry",
    "other",
]
Intent = Literal[
    "request_information",
    "track_order",
    "request_return",
    "request_refund",
    "check_refund_status",
    "cancel_order",
    "report_fit_issue",
    "report_damaged_item",
    "report_problem",
    "change_account_details",
    "raise_complaint",
    "unknown",
]
Priority = Literal["low", "medium", "high", "urgent"]
Sentiment = Literal["positive", "neutral", "negative"]
TriageEvidenceField = Literal[
    "category",
    "intent",
    "priority",
    "sentiment",
    "summary",
    "escalation",
]
GroundedEvidenceField = Literal["category", "intent", "priority", "sentiment"]
DecisionConfidence = Literal["low", "medium", "high"]


class TriageEvidence(BaseModel):
    field: TriageEvidenceField
    activity_id: UUID | None = None
    excerpt: str = Field(min_length=1, max_length=500)
    reason: str = Field(min_length=1, max_length=500)


class TriageModelOutput(BaseModel):
    category: Category
    intent: Intent
    model_priority: Priority
    sentiment: Sentiment
    summary: str = Field(min_length=1, max_length=1000)
    category_confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Model-reported confidence in the category prediction.",
    )
    intent_confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Model-reported confidence in the intent prediction.",
    )
    priority_confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Model-reported confidence in the priority prediction.",
    )
    sentiment_confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Model-reported confidence in the sentiment prediction.",
    )
    overall_confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Model-reported overall confidence, not backend decision confidence.",
    )
    evidence: list[TriageEvidence] = Field(default_factory=list, max_length=20)
    escalation_hint: bool = False
    escalation_hint_reasons: list[str] = Field(default_factory=list, max_length=20)


class ModelConfidence(BaseModel):
    category: float = Field(ge=0.0, le=1.0)
    intent: float = Field(ge=0.0, le=1.0)
    priority: float = Field(ge=0.0, le=1.0)
    sentiment: float = Field(ge=0.0, le=1.0)
    overall: float = Field(ge=0.0, le=1.0)


class EvidenceStrength(BaseModel):
    method: Literal["grounded_field_coverage"] = "grounded_field_coverage"
    grounded_fields: list[GroundedEvidenceField]
    coverage: float = Field(
        ge=0.0,
        le=1.0,
        description=(
            "Fraction of category, intent, priority, and sentiment fields "
            "with an exact-source evidence excerpt; this is not a probability."
        ),
    )


class TriageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    triage_id: UUID = Field(validation_alias="id")
    ticket_id: UUID
    category: Category
    intent: Intent
    model_priority: Priority
    priority: Priority
    sentiment: Sentiment
    summary: str
    escalation_required: bool
    escalation_reasons: list[str]
    model_confidence: ModelConfidence
    evidence_strength: EvidenceStrength
    decision_confidence: DecisionConfidence
    evidence: list[TriageEvidence]
    model_name: str
    model_version: str
    prompt_version: str
    status: Literal["succeeded"]
    created_at: datetime
