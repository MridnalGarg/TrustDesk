
import uuid

from sqlalchemy import (
    ForeignKey,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.models.tenants import Tenant
    from app.models.orders import Order
    from app.models.tickets import Ticket


class Customer(Base):
    __tablename__ = "customers"

    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "external_customer_id",
            name="uq_customer_tenant_external_id",
        ),
        # Required as the target of future composite foreign keys.
        UniqueConstraint(
            "tenant_id",
            "id",
            name="uq_customer_tenant_id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id"),
        nullable=False,
        index=True,
    )

    external_customer_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    email: Mapped[str | None] = mapped_column(
        String(320),
        nullable=True,
    )

    tenant: Mapped["Tenant"] = relationship(
        "Tenant",
        back_populates="customers",
    )

    orders: Mapped[list["Order"]] = relationship(
        "Order",
        back_populates="customer",
    )

    tickets: Mapped[list["Ticket"]] = relationship(
        "Ticket",
        back_populates="customer",
    )