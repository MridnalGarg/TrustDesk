import unittest

from app.schemas.triage import ModelConfidence, TriageModelOutput
from app.services.triage_policy import (
    apply_triage_policy,
    calculate_evidence_strength,
    derive_decision_confidence,
)


class TriagePolicyTests(unittest.TestCase):
    def test_evidence_strength_is_grounded_field_coverage(self) -> None:
        strength = calculate_evidence_strength(
            ["category", "intent", "intent", "summary", "unrecognized"]
        )

        self.assertEqual(strength.grounded_fields, ["category", "intent"])
        self.assertEqual(strength.coverage, 0.5)
        self.assertEqual(strength.method, "grounded_field_coverage")

    def test_decision_confidence_uses_model_score_and_evidence_separately(self) -> None:
        model_confidence = ModelConfidence(
            category=0.9,
            intent=0.9,
            priority=0.9,
            sentiment=0.9,
            overall=0.9,
        )
        full_evidence = calculate_evidence_strength(
            ["category", "intent", "priority", "sentiment"]
        )
        partial_evidence = calculate_evidence_strength(
            ["category", "intent"]
        )

        self.assertEqual(
            derive_decision_confidence(model_confidence, full_evidence),
            "high",
        )
        self.assertEqual(
            derive_decision_confidence(model_confidence, partial_evidence),
            "medium",
        )
        self.assertEqual(
            derive_decision_confidence(
                ModelConfidence(
                    category=0.9,
                    intent=0.9,
                    priority=0.9,
                    sentiment=0.9,
                    overall=0.4,
                ),
                full_evidence,
            ),
            "low",
        )

    def test_security_text_overrides_model_priority(self) -> None:
        output = TriageModelOutput(
            category="account_and_authentication",
            intent="report_problem",
            model_priority="medium",
            sentiment="negative",
            summary="The account appears to be compromised.",
            category_confidence=0.9,
            intent_confidence=0.9,
            priority_confidence=0.9,
            sentiment_confidence=0.9,
            overall_confidence=0.9,
            evidence=[],
            escalation_hint=False,
            escalation_hint_reasons=[],
        )

        priority, required, reasons = apply_triage_policy(
            "My account was hacked and there was unauthorized access.",
            output,
        )

        self.assertEqual(priority, "high")
        self.assertTrue(required)
        self.assertIn("security incident", reasons)

    def test_routine_order_tracking_stays_low_despite_asap_request(self) -> None:
        text = (
            "My order is delayed. Can you tell me the updated delivery date "
            "and get it here ASAP?"
        )
        output = TriageModelOutput(
            category="order_and_delivery",
            intent="track_order",
            model_priority="medium",
            sentiment="neutral",
            summary="The customer asks for a delivery status update.",
            category_confidence=0.9,
            intent_confidence=0.9,
            priority_confidence=0.9,
            sentiment_confidence=0.9,
            overall_confidence=0.9,
            evidence=[
                {
                    "field": field,
                    "excerpt": "My order is delayed.",
                    "reason": "The ticket discusses the order delay.",
                }
                for field in ("category", "intent", "priority", "sentiment")
            ],
        )

        priority, required, reasons = apply_triage_policy(text, output)

        self.assertEqual(priority, "low")
        self.assertFalse(required)
        self.assertEqual(reasons, [])

    def test_critical_impact_can_still_raise_order_tracking_priority(self) -> None:
        output = TriageModelOutput(
            category="order_and_delivery",
            intent="track_order",
            model_priority="low",
            sentiment="negative",
            summary="The delayed order is causing financial loss.",
            category_confidence=0.9,
            intent_confidence=0.9,
            priority_confidence=0.9,
            sentiment_confidence=0.9,
            overall_confidence=0.9,
            evidence=[],
        )

        priority, _, _ = apply_triage_policy(
            "My order delay is causing financial loss.",
            output,
        )

        self.assertEqual(priority, "urgent")

    def test_low_confidence_requires_escalation(self) -> None:
        output = TriageModelOutput(
            category="other",
            intent="unknown",
            model_priority="low",
            sentiment="neutral",
            summary="The request is unclear.",
            category_confidence=0.3,
            intent_confidence=0.3,
            priority_confidence=0.3,
            sentiment_confidence=0.5,
            overall_confidence=0.3,
            evidence=[],
            escalation_hint=False,
            escalation_hint_reasons=[],
        )

        priority, required, reasons = apply_triage_policy("Help.", output)

        self.assertEqual(priority, "low")
        self.assertTrue(required)
        self.assertIn("insufficient information", reasons)
        self.assertIn("low-confidence classification", reasons)
        self.assertIn("weak supporting evidence", reasons)
        self.assertIn("low decision confidence", reasons)
