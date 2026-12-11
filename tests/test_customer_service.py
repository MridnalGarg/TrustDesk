import unittest
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.session import Base
from app.models.customer import Customer
from app.models.tenant import Tenant
from app.schemas.customer import CustomerCreate, CustomerUpdate
from app.services.customer_service import CustomerService


class CustomerServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(
            self.engine,
            tables=[Tenant.__table__, Customer.__table__],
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
        self.service = CustomerService(self.db)

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()

    def test_list_and_detail_are_tenant_scoped(self) -> None:
        customer = self.service.create_customer(
            self.tenant_id,
            CustomerCreate(external_customer_id="A-1", name="Alice"),
        )
        self.service.create_customer(
            self.other_tenant_id,
            CustomerCreate(external_customer_id="B-1", name="Bob"),
        )

        self.assertEqual(
            [item.id for item in self.service.get_all_customers(self.tenant_id)],
            [customer.id],
        )
        self.assertIsNone(
            self.service.get_customer(self.other_tenant_id, customer.id)
        )

    def test_duplicate_external_id_is_rejected_within_tenant(self) -> None:
        payload = CustomerCreate(external_customer_id="A-1", name="Alice")
        self.service.create_customer(self.tenant_id, payload)

        with self.assertRaisesRegex(ValueError, "external_customer_id"):
            self.service.create_customer(self.tenant_id, payload)

    def test_patch_can_clear_email_but_not_name(self) -> None:
        customer = self.service.create_customer(
            self.tenant_id,
            CustomerCreate(
                external_customer_id="A-1",
                name="Alice",
                email="alice@example.com",
            ),
        )

        updated = self.service.update_customer(
            self.tenant_id,
            customer.id,
            CustomerUpdate(email=None),
        )

        self.assertIsNotNone(updated)
        self.assertIsNone(updated.email)
        with self.assertRaises(ValidationError):
            CustomerUpdate.model_validate({"name": None})


if __name__ == "__main__":
    unittest.main()
