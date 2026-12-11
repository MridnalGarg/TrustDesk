import unittest
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.session import Base
from app.models.customer import Customer
from app.models.order import Order
from app.models.tenant import Tenant
from app.schemas.customer import CustomerCreate
from app.schemas.order import OrderCreate
from app.services.customer_service import CustomerService
from app.services.order_service import OrderService


class OrderServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(
            self.engine,
            tables=[Tenant.__table__, Customer.__table__, Order.__table__],
        )
        self.db = Session(self.engine)
        self.tenant_id = uuid4()
        self.other_tenant_id = uuid4()
        self.db.add_all(
            [
                Tenant(id=self.tenant_id, name="Tenant A"),
                Tenant(id=self.other_tenant_id, name="Tenant B"),
            ]
        )
        self.db.commit()
        self.customer = CustomerService(self.db).create_customer(
            self.tenant_id,
            CustomerCreate(external_customer_id="A-1", name="Alice"),
        )
        self.service = OrderService(self.db)

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def test_create_and_list_orders_are_tenant_scoped(self) -> None:
        order = self.service.create_order(
            self.tenant_id,
            OrderCreate(
                customer_id=self.customer.id,
                external_order_id="ORDER-1",
                status="open",
            ),
        )
        other_customer = CustomerService(self.db).create_customer(
            self.other_tenant_id,
            CustomerCreate(external_customer_id="B-1", name="Bob"),
        )
        self.service.create_order(
            self.other_tenant_id,
            OrderCreate(
                customer_id=other_customer.id,
                external_order_id="ORDER-1",
                status="open",
            ),
        )

        self.assertEqual(
            [item.id for item in self.service.get_all_orders(self.tenant_id)],
            [order.id],
        )
        self.assertIsNone(self.service.get_order(self.other_tenant_id, order.id))

    def test_list_orders_can_filter_and_paginate(self) -> None:
        first = self.service.create_order(
            self.tenant_id,
            OrderCreate(
                customer_id=self.customer.id,
                external_order_id="ORDER-1",
                status="open",
            ),
        )
        self.service.create_order(
            self.tenant_id,
            OrderCreate(
                customer_id=self.customer.id,
                external_order_id="ORDER-2",
                status="closed",
            ),
        )

        orders = self.service.get_all_orders(
            self.tenant_id,
            status="open",
            customer_id=self.customer.id,
            limit=1,
        )

        self.assertEqual([order.id for order in orders], [first.id])

    def test_create_rejects_missing_customer_and_duplicate_external_id(self) -> None:
        payload = OrderCreate(
            customer_id=self.customer.id,
            external_order_id="ORDER-1",
            status="open",
        )
        self.service.create_order(self.tenant_id, payload)

        with self.assertRaisesRegex(ValueError, "external_order_id"):
            self.service.create_order(self.tenant_id, payload)
        with self.assertRaisesRegex(LookupError, "Customer not found"):
            self.service.create_order(
                self.tenant_id,
                OrderCreate(
                    customer_id=uuid4(),
                    external_order_id="ORDER-2",
                    status="open",
                ),
            )


if __name__ == "__main__":
    unittest.main()
