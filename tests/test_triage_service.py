import json
import unittest
from uuid import uuid4

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.session import Base
from app.models.customer import Customer
from app.models.tenant import Tenant
from app.models.ticket import Ticket
from app.models.ticket_activity import TicketActivity
from app.models.ticket_triage import TicketTriageResult
from app.models.agent_execution_trace import AgentExecutionTrace
from app.services.llm_adapter import LLMAdapter, LLMAdapterError
from app.services.triage_service import (
    TicketTriageService,
    TriageUnavailableError,
)
from app.services.triage_prompt import build_triage_prompt


class FakeAdapter(LLMAdapter):
    def generate_structured(self, system_prompt: str, user_prompt: str) -> str:
        return """
        {
          "category": "refund_and_cancellation",
          "intent": "request_refund",
          "model_priority": "medium",
          "sentiment": "negative",
          "summary": "The customer wants a refund for a damaged order.",
          "category_confidence": 0.9,
          "intent_confidence": 0.9,
          "priority_confidence": 0.8,
          "sentiment_confidence": 0.9,
          "overall_confidence": 0.88,
          "evidence": [{
            "field": "intent",
            "excerpt": "I want a refund",
            "reason": "The customer explicitly requests a refund."
          }],
          "escalation_hint": false,
          "escalation_hint_reasons": []
        }
        """


class FailingAdapter(LLMAdapter):
    def generate_structured(self, system_prompt: str, user_prompt: str) -> str:
        raise LLMAdapterError("provider unavailable")


class InvalidThenValidAdapter(LLMAdapter):
    def __init__(self) -> None:
        self.system_prompts: list[str] = []

    def generate_structured(self, system_prompt: str, user_prompt: str) -> str:
        self.system_prompts.append(system_prompt)
        if len(self.system_prompts) == 1:
            return '{"category":"invalid_category"}'
        return FakeAdapter().generate_structured(system_prompt, user_prompt)


class InvalidAdapter(LLMAdapter):
    def generate_structured(self, system_prompt: str, user_prompt: str) -> str:
        return '{"category":"private_invalid_value"}'


class TriageServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(
            self.engine,
            tables=[
                Tenant.__table__,
                Customer.__table__,
                Ticket.__table__,
                TicketActivity.__table__,
                TicketTriageResult.__table__,
                AgentExecutionTrace.__table__,
            ],
        )
        self.db = Session(self.engine)
        self.tenant_id = uuid4()
        self.other_tenant_id = uuid4()
        self.db.add_all([
            Tenant(id=self.tenant_id, name="Tenant A"),
            Tenant(id=self.other_tenant_id, name="Tenant B"),
        ])
        self.db.commit()
        self.customer = Customer(
            tenant_id=self.tenant_id,
            external_customer_id="CUST-A",
            name="Alice",
        )
        self.db.add(self.customer)
        self.db.commit()
        self.ticket = Ticket(
            tenant_id=self.tenant_id,
            customer_id=self.customer.id,
            channel="email",
            subject="Damaged order",
            body="I want a refund because the item arrived damaged.",
            status="open",
        )
        self.db.add(self.ticket)
        self.db.commit()
        self.service = TicketTriageService(self.db, adapter=FakeAdapter())

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def test_prompt_includes_triage_output_schema(self) -> None:
        system_prompt, _ = build_triage_prompt(
            uuid4(),
            "Damaged order",
            "The item arrived damaged.",
            [],
        )

        self.assertIn('"category_confidence"', system_prompt)
        self.assertIn('"refund_and_cancellation"', system_prompt)

    def test_triage_persists_tenant_scoped_result(self) -> None:
        result = self.service.triage(self.tenant_id, self.ticket.id)

        self.assertEqual(result.tenant_id, self.tenant_id)
        self.assertEqual(result.category, "refund_and_cancellation")
        self.assertEqual(result.intent, "request_refund")
        self.assertEqual(result.priority, "medium")
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(result.model_confidence["overall"], 0.88)
        self.assertEqual(result.evidence_strength["coverage"], 0.25)
        self.assertEqual(result.decision_confidence, "low")

        latest = self.service.get_latest(self.tenant_id, self.ticket.id)
        self.assertIsNotNone(latest)
        self.assertEqual(latest.id, result.id)
        self.assertIsNone(
            self.service.get_latest(self.other_tenant_id, self.ticket.id)
        )

    def test_cross_tenant_ticket_is_not_found(self) -> None:
        with self.assertRaisesRegex(LookupError, "Ticket not found"):
            self.service.triage(self.other_tenant_id, self.ticket.id)

    def test_provider_failure_persists_failed_trace(self) -> None:
        service = TicketTriageService(self.db, adapter=FailingAdapter())

        with self.assertRaises(TriageUnavailableError) as raised:
            service.triage(self.tenant_id, self.ticket.id)
        self.assertEqual(raised.exception.code, "provider_error")

        trace = self.db.execute(
            select(AgentExecutionTrace)
            .where(AgentExecutionTrace.ticket_id == self.ticket.id)
            .order_by(AgentExecutionTrace.started_at.desc())
        ).scalar()
        self.assertIsNotNone(trace)
        self.assertEqual(trace.status, "failed")
        self.assertEqual(trace.error_code, "provider_error")

    def test_invalid_output_retry_includes_validation_feedback(self) -> None:
        adapter = InvalidThenValidAdapter()
        service = TicketTriageService(self.db, adapter=adapter)

        result = service.triage(self.tenant_id, self.ticket.id)

        self.assertEqual(result.status, "succeeded")
        self.assertEqual(len(adapter.system_prompts), 2)
        self.assertIn("failed schema validation", adapter.system_prompts[1])
        self.assertIn("category", adapter.system_prompts[1])

    def test_invalid_output_trace_records_safe_validation_details(self) -> None:
        service = TicketTriageService(self.db, adapter=InvalidAdapter())

        with self.assertRaises(TriageUnavailableError) as raised:
            service.triage(self.tenant_id, self.ticket.id)

        self.assertEqual(raised.exception.code, "model_output_invalid")
        trace = self.db.execute(
            select(AgentExecutionTrace)
            .where(AgentExecutionTrace.ticket_id == self.ticket.id)
            .order_by(AgentExecutionTrace.started_at.desc())
        ).scalar()
        self.assertEqual(trace.error_code, "model_output_invalid")
        validation_errors = trace.response_metadata["validation_errors"]
        self.assertEqual(validation_errors[0]["path"], "category")
        self.assertNotIn(
            "private_invalid_value",
            json.dumps(trace.response_metadata),
        )
