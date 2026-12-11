
from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TicketCreate(BaseModel):
    customer_id: UUID
    order_id: UUID | None = None
    channel: str = Field(min_length=1, max_length=50)
    subject: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1)


class TicketUpdate(BaseModel):
    order_id: UUID | None = None
    channel: str | None = Field(default=None, min_length=1, max_length=50)
    subject: str | None = Field(default=None, min_length=1, max_length=255)
    body: str | None = Field(default=None, min_length=1)
    status: str | None = Field(default=None, min_length=1, max_length=50)

    @model_validator(mode="after")
    def reject_null_non_nullable_fields(self) -> TicketUpdate:
        non_nullable_fields = {"channel", "subject", "body", "status"}
        invalid_fields = [
            field
            for field in non_nullable_fields & self.model_fields_set
            if getattr(self, field) is None
        ]
        if invalid_fields:
            raise ValueError(
                f"Fields cannot be null: {', '.join(sorted(invalid_fields))}"
            )
        return self


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ticket_id: UUID = Field(validation_alias="id")
    customer_id: UUID
    order_id: UUID | None
    channel: str
    subject: str
    body: str
    created_at: datetime
    status: str


class TicketMessageCreate(BaseModel):
    sender_type: Literal["customer", "agent"]
    sender_id: UUID | None = None
    content: str = Field(min_length=1)


class TicketActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    activity_id: UUID = Field(validation_alias="id")
    ticket_id: UUID
    activity_type: str
    actor_type: str | None
    actor_id: UUID | None
    content: str | None
    old_status: str | None
    new_status: str | None
    details: dict[str, object] | None
    created_at: datetime
