from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.order import Order


class OrderRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_all_by_tenant(
        self,
        tenant_id: UUID,
        *,
        status: str | None = None,
        customer_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Order]:
        statement = select(Order).where(Order.tenant_id == tenant_id)
        if status is not None:
            statement = statement.where(Order.status == status)
        if customer_id is not None:
            statement = statement.where(Order.customer_id == customer_id)

        statement = (
            statement.order_by(Order.created_at.desc(), Order.id)
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(statement).all())

    def get_by_id(self, tenant_id: UUID, order_id: UUID) -> Order | None:
        statement = select(Order).where(
            Order.tenant_id == tenant_id,
            Order.id == order_id,
        )
        return self.db.scalar(statement)

    def get_by_external_id(
        self,
        tenant_id: UUID,
        external_order_id: str,
    ) -> Order | None:
        statement = select(Order).where(
            Order.tenant_id == tenant_id,
            Order.external_order_id == external_order_id,
        )
        return self.db.scalar(statement)

    def customer_exists(self, tenant_id: UUID, customer_id: UUID) -> bool:
        statement = select(Customer.id).where(
            Customer.tenant_id == tenant_id,
            Customer.id == customer_id,
        )
        return self.db.scalar(statement) is not None

    def create(self, order: Order) -> Order:
        try:
            self.db.add(order)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise

        self.db.refresh(order)
        return order
