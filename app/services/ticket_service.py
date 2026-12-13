
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.ticket import Ticket
from app.models.ticket_activity import TicketActivity
from app.repositories.ticket_repository import TicketRepository
from app.schemas.ticket import TicketCreate, TicketMessageCreate, TicketUpdate


class TicketService:

    def __init__(self, db: Session):
        self.repository = TicketRepository(db)

    def get_all_tickets(
        self,
        tenant_id: UUID,
        *,
        status: str | None = None,
        customer_id: UUID | None = None,
        order_id: UUID | None = None,
        channel: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Ticket]:
        return self.repository.get_all_by_tenant(
            tenant_id,
            status=status,
            customer_id=customer_id,
            order_id=order_id,
            channel=channel,
            limit=limit,
            offset=offset,
        )

    def get_ticket(self, tenant_id: UUID, ticket_id: UUID) -> Ticket | None:
        return self.repository.get_by_id(tenant_id, ticket_id)

    def create_ticket(self, tenant_id: UUID, payload: TicketCreate) -> Ticket:
        if not self.repository.customer_exists(tenant_id, payload.customer_id):
            raise LookupError("Customer not found")
        if payload.order_id is not None and not self.repository.order_matches_customer(
            tenant_id,
            payload.order_id,
            payload.customer_id,
        ):
            raise LookupError("Order not found for customer")

        ticket = Ticket(tenant_id=tenant_id, **payload.model_dump())
        activity = TicketActivity(
            tenant_id=tenant_id,
            ticket=ticket,
            activity_type="created",
        )
        return self.repository.create(ticket, activity)

    def update_ticket(
        self,
        tenant_id: UUID,
        ticket_id: UUID,
        payload: TicketUpdate,
    ) -> Ticket | None:
        ticket = self.repository.get_by_id(tenant_id, ticket_id)
        if ticket is None:
            return None

        changes = payload.model_dump(exclude_unset=True)
        if "order_id" in changes and changes["order_id"] is not None:
            if not self.repository.order_matches_customer(
                tenant_id,
                changes["order_id"],
                ticket.customer_id,
            ):
                raise LookupError("Order not found for customer")

        changes = {
            key: value
            for key, value in changes.items()
            if (value is not None or key == "order_id")
            and value != getattr(ticket, key)
        }
        if not changes:
            return ticket

        previous_status = ticket.status
        for field, value in changes.items():
            setattr(ticket, field, value)

        status_changed = ticket.status != previous_status
        activity = TicketActivity(
            tenant_id=tenant_id,
            ticket_id=ticket.id,
            activity_type="status_changed" if status_changed else "ticket_updated",
            old_status=previous_status if status_changed else None,
            new_status=ticket.status if status_changed else None,
            details={
                key: str(value) if isinstance(value, UUID) else value
                for key, value in changes.items()
                if key != "status"
            },
        )
        if not activity.details:
            activity.details = None
        return self.repository.update(ticket, activity)

    def get_ticket_history(
        self,
        tenant_id: UUID,
        ticket_id: UUID,
    ) -> list[TicketActivity] | None:
        if self.repository.get_by_id(tenant_id, ticket_id) is None:
            return None
        return self.repository.get_activities(tenant_id, ticket_id)

    def add_message(
        self,
        tenant_id: UUID,
        ticket_id: UUID,
        payload: TicketMessageCreate,
        actor_user_id: UUID,
    ) -> TicketActivity | None:
        if self.repository.get_by_id(tenant_id, ticket_id) is None:
            return None

        activity = TicketActivity(
            tenant_id=tenant_id,
            ticket_id=ticket_id,
            activity_type="message",
            actor_type=payload.sender_type,
            actor_id=payload.sender_id if payload.sender_id is not None else (
                actor_user_id if payload.sender_type == "agent" else None
            ),
            content=payload.content,
        )

        return self.repository.add_activity(activity)