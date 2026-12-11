
import uuid
from datetime import datetime, timezone

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.tenant import Tenant
from app.models.customer import Customer
from app.models.order import Order
from app.models.ticket import Ticket


# Stable IDs make repeated development runs predictable.
TENANT_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
CUSTOMER_ID = uuid.UUID("00000000-0000-0000-0000-000000000002")
ORDER_ID = uuid.UUID("00000000-0000-0000-0000-000000000003")
TICKET_ID = uuid.UUID("00000000-0000-0000-0000-000000000004")


def seed_database():
    db = SessionLocal()

    try:
        # Create tenant if it doesn't exist.
        tenant = db.get(Tenant, TENANT_ID)

        if tenant is None:
            tenant = Tenant(
                id=TENANT_ID,
                name="TrustDesk Demo Tenant",
            )
            db.add(tenant)
            db.flush()

        # Create customer if it doesn't exist.
        customer = db.get(Customer, CUSTOMER_ID)

        if customer is None:
            customer = Customer(
                id=CUSTOMER_ID,
                tenant_id=TENANT_ID,
                external_customer_id="CUST-1001",
                name="Alex Morgan",
                email="alex@example.com",
            )
            db.add(customer)
            db.flush()

        # Create order if it doesn't exist.
        order = db.get(Order, ORDER_ID)

        if order is None:
            order = Order(
                id=ORDER_ID,
                tenant_id=TENANT_ID,
                customer_id=CUSTOMER_ID,
                external_order_id="ORD-1001",
                status="shipped",
                created_at=datetime.now(timezone.utc),
            )
            db.add(order)
            db.flush()

        # Create ticket if it doesn't exist.
        ticket = db.get(Ticket, TICKET_ID)

        if ticket is None:
            ticket = Ticket(
                id=TICKET_ID,
                tenant_id=TENANT_ID,
                customer_id=CUSTOMER_ID,
                order_id=ORDER_ID,
                channel="email",
                subject="Where is my order?",
                body="My order was supposed to arrive yesterday. Can you check its status?",
                status="open",
                created_at=datetime.now(timezone.utc),
            )
            db.add(ticket)

        db.commit()
        print("Development seed data created successfully.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
