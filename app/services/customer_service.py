from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.repositories.customer_repository import CustomerRepository
from app.schemas.customer import CustomerCreate, CustomerUpdate


class CustomerService:
    def __init__(self, db: Session):
        self.repository = CustomerRepository(db)

    def get_all_customers(
        self,
        tenant_id: UUID,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Customer]:
        return self.repository.get_all_by_tenant(
            tenant_id,
            limit=limit,
            offset=offset,
        )

    def get_customer(self, tenant_id: UUID, customer_id: UUID) -> Customer | None:
        return self.repository.get_by_id(tenant_id, customer_id)

    def create_customer(
        self,
        tenant_id: UUID,
        payload: CustomerCreate,
    ) -> Customer:
        if self.repository.get_by_external_id(
            tenant_id,
            payload.external_customer_id,
        ):
            raise ValueError("Customer external_customer_id already exists")

        customer = Customer(tenant_id=tenant_id, **payload.model_dump())
        try:
            return self.repository.create(customer)
        except IntegrityError as error:
            if self.repository.get_by_external_id(
                tenant_id,
                payload.external_customer_id,
            ):
                raise ValueError(
                    "Customer external_customer_id already exists"
                ) from error
            raise

    def update_customer(
        self,
        tenant_id: UUID,
        customer_id: UUID,
        payload: CustomerUpdate,
    ) -> Customer | None:
        customer = self.repository.get_by_id(tenant_id, customer_id)
        if customer is None:
            return None

        changes = payload.model_dump(exclude_unset=True)
        changes = {
            field: value
            for field, value in changes.items()
            if value != getattr(customer, field)
        }
        if not changes:
            return customer

        for field, value in changes.items():
            setattr(customer, field, value)
        return self.repository.update(customer)
