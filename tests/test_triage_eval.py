import json
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

from app.evals.triage_eval import evaluate_case, load_dataset
from app.api.v1.tickets import _triage_response
from app.services.llm_adapter import LLMAdapter


class StaticAdapter(LLMAdapter):
    def generate_structured(self, system_prompt: str, user_prompt: str) -> str:
        return json.dumps(
            {
                "category": "order_and_delivery",
                "intent": "track_order",
                "model_priority": "low",
                "sentiment": "neutral",
                "summary": "The customer wants an order status update.",
                "category_confidence": 0.9,
                "intent_confidence": 0.9,
                "priority_confidence": 0.9,
                "sentiment_confidence": 0.9,
                "overall_confidence": 0.9,
                "evidence": [
                    {
                        "field": field,
                        "excerpt": "Where is my order?",
                        "reason": "The ticket explicitly supports this field.",
                    }
                    for field in ("category", "intent", "priority", "sentiment")
                ],
            }
        )


class TriageEvaluationTests(unittest.TestCase):
    def test_ecommerce_eval_cases_cover_requested_intents(self) -> None:
        case_ids = {case["id"] for case in load_dataset()}

        self.assertTrue(
            {
                "ecommerce-track-order",
                "ecommerce-track-order-asap",
                "ecommerce-request-return",
                "ecommerce-refund-status",
                "ecommerce-fit-issue",
                "ecommerce-damaged-item",
            }.issubset(case_ids)
        )

    def test_evaluation_checks_labels_and_reports_distinct_signals(self) -> None:
        case = {
            "id": "ecommerce-track-order",
            "text": "Where is my order?",
            "category": "order_and_delivery",
            "intent": "track_order",
            "priority": "low",
            "sentiment": "neutral",
            "escalation_required": False,
        }

        result = evaluate_case(StaticAdapter(), case)

        self.assertTrue(result["passed"])
        self.assertEqual(result["evidence_strength"]["coverage"], 1.0)
        self.assertEqual(result["decision_confidence"], "high")
        self.assertIn("model_confidence", result)

    def test_api_response_exposes_three_distinct_signals(self) -> None:
        result = SimpleNamespace(
            id=uuid4(),
            ticket_id=uuid4(),
            category="order_and_delivery",
            intent="track_order",
            model_priority="low",
            priority="low",
            sentiment="neutral",
            summary="The customer asks for an order update.",
            escalation_required=False,
            escalation_reasons=[],
            model_confidence={
                "category": 0.9,
                "intent": 0.9,
                "priority": 0.9,
                "sentiment": 0.7,
                "overall": 0.9,
            },
            evidence_strength={
                "method": "grounded_field_coverage",
                "grounded_fields": [
                    "category",
                    "intent",
                    "priority",
                    "sentiment",
                ],
                "coverage": 1.0,
            },
            decision_confidence="high",
            evidence=[
                {
                    "field": field,
                    "excerpt": "Where is my order?",
                    "reason": "The excerpt supports this prediction.",
                }
                for field in ("category", "intent", "priority", "sentiment")
            ],
            model_name="test-model",
            model_version="test-model",
            prompt_version="triage-v2",
            status="succeeded",
            created_at=datetime.now(timezone.utc),
        )

        response = _triage_response(result)

        self.assertEqual(response.model_confidence.overall, 0.9)
        self.assertEqual(response.evidence_strength.coverage, 1.0)
        self.assertEqual(response.decision_confidence, "high")

        result.evidence_strength = None
        result.decision_confidence = None
        legacy_response = _triage_response(result)

        self.assertEqual(legacy_response.evidence_strength.coverage, 1.0)
        self.assertEqual(legacy_response.decision_confidence, "high")


if __name__ == "__main__":
    unittest.main()
