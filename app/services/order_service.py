from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.order import Order
from app.repositories.order_repository import OrderRepository
from app.schemas.order import OrderCreate


class OrderService:
    def __init__(self, db: Session):
        self.repository = OrderRepository(db)

    def get_all_orders(
        self,
        tenant_id: UUID,
        *,
        status: str | None = None,
        customer_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Order]:
        return self.repository.get_all_by_tenant(
            tenant_id,
            status=status,
            customer_id=customer_id,
            limit=limit,
            offset=offset,
        )

    def get_order(self, tenant_id: UUID, order_id: UUID) -> Order | None:
        return self.repository.get_by_id(tenant_id, order_id)

    def create_order(self, tenant_id: UUID, payload: OrderCreate) -> Order:
        if not self.repository.customer_exists(tenant_id, payload.customer_id):
            raise LookupError("Customer not found")
        if self.repository.get_by_external_id(
            tenant_id,
            payload.external_order_id,
        ):
            raise ValueError("Order external_order_id already exists")

        order = Order(tenant_id=tenant_id, **payload.model_dump())
        try:
            return self.repository.create(order)
        except IntegrityError as error:
            if self.repository.get_by_external_id(
                tenant_id,
                payload.external_order_id,
            ):
                raise ValueError(
                    "Order external_order_id already exists"
                ) from error
            raise
