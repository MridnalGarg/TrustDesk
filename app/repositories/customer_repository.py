from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.customer import Customer


class CustomerRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_all_by_tenant(
        self,
        tenant_id: UUID,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Customer]:
        statement = (
            select(Customer)
            .where(Customer.tenant_id == tenant_id)
            .order_by(Customer.name, Customer.id)
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(statement).all())

    def get_by_id(self, tenant_id: UUID, customer_id: UUID) -> Customer | None:
        statement = select(Customer).where(
            Customer.tenant_id == tenant_id,
            Customer.id == customer_id,
        )
        return self.db.scalar(statement)

    def get_by_external_id(
        self,
        tenant_id: UUID,
        external_customer_id: str,
    ) -> Customer | None:
        statement = select(Customer).where(
            Customer.tenant_id == tenant_id,
            Customer.external_customer_id == external_customer_id,
        )
        return self.db.scalar(statement)

    def create(self, customer: Customer) -> Customer:
        try:
            self.db.add(customer)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise

        self.db.refresh(customer)
        return customer

    def update(self, customer: Customer) -> Customer:
        self.db.commit()
        self.db.refresh(customer)
        return customer
