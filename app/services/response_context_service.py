import hashlib
import json
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.config import settings
from app.repositories.customer_repository import CustomerRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.ticket_repository import TicketRepository
from app.repositories.triage_repository import TriageRepository
from app.services.knowledge_search_service import KnowledgeSearchService


@dataclass
class ResponseContext:
    data: dict[str, object]
    knowledge_results: list[object]
    triage_id: UUID | None
    context_hash: str


class ResponseContextService:
    def __init__(self, db: Session):
        self.ticket_repository = TicketRepository(db)
        self.customer_repository = CustomerRepository(db)
        self.order_repository = OrderRepository(db)
        self.triage_repository = TriageRepository(db)
        self.knowledge_search = KnowledgeSearchService(db)

    def build(self, tenant_id: UUID, ticket_id: UUID) -> tuple[object | None, ResponseContext | None]:
        ticket = self.ticket_repository.get_by_id(tenant_id, ticket_id)
        if ticket is None:
            return None, None

        activities = self.ticket_repository.get_activities(tenant_id, ticket_id)[
            -settings.RESPONSE_MAX_ACTIVITIES :
        ]
        customer = self.customer_repository.get_by_id(tenant_id, ticket.customer_id)
        order = (
            self.order_repository.get_by_id(tenant_id, ticket.order_id)
            if ticket.order_id is not None
            else None
        )
        triage = self.triage_repository.get_latest(tenant_id, ticket_id)

        recent_messages = [
            {
                "activity_id": str(activity.id),
                "actor_type": activity.actor_type,
                "activity_type": activity.activity_type,
                "content": activity.content,
                "created_at": activity.created_at.isoformat(),
            }
            for activity in activities
            if activity.activity_type in {"message", "created"} and activity.content is not None
        ]

        ticket_text = "\n".join(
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
        if len(ticket_text) > settings.RESPONSE_MAX_TICKET_CHARS:
            ticket_text = ticket_text[-settings.RESPONSE_MAX_TICKET_CHARS :]

        triage_data = None
        if triage is not None:
            triage_data = {
                "triage_id": str(triage.id),
                "category": triage.category,
                "intent": triage.intent,
                "priority": triage.priority,
                "sentiment": triage.sentiment,
                "summary": triage.summary,
                "decision_confidence": triage.decision_confidence,
                "escalation_required": triage.escalation_required,
                "escalation_reasons": triage.escalation_reasons,
            }

        query_parts = [ticket.subject, ticket_text]
        if triage is not None:
            query_parts.extend([triage.category, triage.intent])
        if order is not None:
            query_parts.extend([order.external_order_id, order.status])
        query = "\n".join(str(part) for part in query_parts if part)[:1000]
        search = self.knowledge_search.search(
            tenant_id,
            query,
            limit=settings.RESPONSE_MAX_KNOWLEDGE_CHUNKS,
        )

        knowledge = [
            {
                "document_id": str(result.document_id),
                "chunk_id": str(result.chunk_id),
                "chunk_index": result.chunk_index,
                "file_name": result.file_name,
                "page_number": result.page_number,
                "section_title": result.section_title,
                "content": result.content,
                "relevance_score": result.relevance_score,
            }
            for result in search.results
        ]

        data = {
            "ticket": {
                "ticket_id": str(ticket.id),
                "subject": ticket.subject,
                "body": ticket.body,
                "channel": ticket.channel,
                "status": ticket.status,
                "order_id": str(ticket.order_id) if ticket.order_id else None,
            },
            "conversation_history": recent_messages,
            "customer": (
                {
                    "customer_id": str(customer.id),
                    "external_customer_id": customer.external_customer_id,
                    "name": customer.name,
                    "email": customer.email,
                }
                if customer is not None
                else None
            ),
            "order": (
                {
                    "order_id": str(order.id),
                    "external_order_id": order.external_order_id,
                    "status": order.status,
                    "created_at": order.created_at.isoformat(),
                }
                if order is not None
                else None
            ),
            "triage": triage_data,
            "knowledge": knowledge,
        }
        encoded = json.dumps(data, ensure_ascii=False, sort_keys=True, default=str)
        context_hash = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
        return ticket, ResponseContext(
            data=data,
            knowledge_results=list(search.results),
            triage_id=triage.id if triage is not None else None,
            context_hash=context_hash,
        )
