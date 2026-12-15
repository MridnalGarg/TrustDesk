import unittest
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.session import Base
from app.models.customer import Customer
from app.models.response_draft import ResponseDraft
from app.models.response_draft_citation import ResponseDraftCitation
from app.models.tenant import Tenant
from app.models.ticket import Ticket
from app.repositories.response_repository import ResponseRepository


class ResponseRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(
            self.engine,
            tables=[
                Tenant.__table__,
                Customer.__table__,
                Ticket.__table__,
                ResponseDraft.__table__,
                ResponseDraftCitation.__table__,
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
            subject="Cancellation",
            body="Can I cancel?",
        )
        self.db.add(self.ticket)
        self.db.commit()
        self.repository = ResponseRepository(self.db)

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def test_draft_approval_is_persisted_and_tenant_scoped(self) -> None:
        draft = ResponseDraft(
            tenant_id=self.tenant_id,
            ticket_id=self.ticket.id,
            draft_text="Please review the cancellation policy.",
            status="draft",
            response_status="ready_for_review",
            missing_information=[],
            escalation_recommended=False,
            escalation_reasons=[],
            reasoning_summary="Supported by policy context.",
            tone="professional",
            model_name="test-model",
            model_version="test-version",
            prompt_version="response-v1",
        )
        draft = self.repository.create_draft(draft, [])
        reviewer_id = uuid4()

        approved = self.repository.approve(
            draft,
            user_id=reviewer_id,
            edited_draft_text="Please review our cancellation terms.",
        )

        self.assertEqual(approved.status, "approved")
        self.assertEqual(approved.approved_by_user_id, reviewer_id)
        self.assertEqual(approved.edited_draft_text, "Please review our cancellation terms.")
        self.assertIsNone(
            self.repository.get_by_id(self.other_tenant_id, draft.id)
        )

    def test_new_draft_supersedes_previous_draft(self) -> None:
        first = ResponseDraft(
            tenant_id=self.tenant_id,
            ticket_id=self.ticket.id,
            draft_text="First draft",
            status="draft",
            response_status="needs_clarification",
            missing_information=["Order number"],
            escalation_recommended=False,
            escalation_reasons=[],
            reasoning_summary="Missing order information.",
            tone="professional",
            model_name="test-model",
            model_version="test-version",
            prompt_version="response-v1",
        )
        first = self.repository.create_draft(first, [])

        second = ResponseDraft(
            tenant_id=self.tenant_id,
            ticket_id=self.ticket.id,
            parent_draft_id=first.id,
            draft_text="Second draft",
            status="draft",
            response_status="ready_for_review",
            missing_information=[],
            escalation_recommended=False,
            escalation_reasons=[],
            reasoning_summary="Evidence is sufficient.",
            tone="professional",
            model_name="test-model",
            model_version="test-version",
            prompt_version="response-v1",
        )
        second = self.repository.create_draft(second, [])

        self.db.refresh(first)
        self.assertEqual(first.status, "superseded")
        self.assertEqual(second.status, "draft")
