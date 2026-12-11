from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.order import Order
from app.models.ticket import Ticket
from app.models.ticket_activity import TicketActivity


class TicketRepository:

    def __init__(self, db: Session):
        self.db = db

    def get_all_by_tenant(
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
        statement = select(Ticket).where(Ticket.tenant_id == tenant_id)
        if status is not None:
            statement = statement.where(Ticket.status == status)
        if customer_id is not None:
            statement = statement.where(Ticket.customer_id == customer_id)
        if order_id is not None:
            statement = statement.where(Ticket.order_id == order_id)
        if channel is not None:
            statement = statement.where(Ticket.channel == channel)

        statement = (
            statement.order_by(Ticket.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(statement).all())

    def get_by_id(self, tenant_id: UUID, ticket_id: UUID) -> Ticket | None:
        statement = select(Ticket).where(
            Ticket.tenant_id == tenant_id,
            Ticket.id == ticket_id,
        )
        return self.db.scalar(statement)

    def customer_exists(self, tenant_id: UUID, customer_id: UUID) -> bool:
        statement = select(Customer.id).where(
            Customer.tenant_id == tenant_id,
            Customer.id == customer_id,
        )
        return self.db.scalar(statement) is not None

    def order_matches_customer(
        self,
        tenant_id: UUID,
        order_id: UUID,
        customer_id: UUID,
    ) -> bool:
        statement = select(Order.id).where(
            Order.tenant_id == tenant_id,
            Order.id == order_id,
            Order.customer_id == customer_id,
        )
        return self.db.scalar(statement) is not None

    def create(self, ticket: Ticket, activity: TicketActivity) -> Ticket:
        self.db.add_all([ticket, activity])
        self.db.commit()
        self.db.refresh(ticket)
        return ticket

    def update(
        self,
        ticket: Ticket,
        activity: TicketActivity | None,
    ) -> Ticket:
        if activity is not None:
            self.db.add(activity)
        self.db.commit()
        self.db.refresh(ticket)
        return ticket

    def add_activity(self, activity: TicketActivity) -> TicketActivity:
        self.db.add(activity)
        self.db.commit()
        self.db.refresh(activity)
        return activity

    def get_activities(
        self,
        tenant_id: UUID,
        ticket_id: UUID,
    ) -> list[TicketActivity]:
        statement = (
            select(TicketActivity)
            .where(
                TicketActivity.tenant_id == tenant_id,
                TicketActivity.ticket_id == ticket_id,
            )
            .order_by(TicketActivity.created_at, TicketActivity.id)
        )
        return list(self.db.scalars(statement).all())