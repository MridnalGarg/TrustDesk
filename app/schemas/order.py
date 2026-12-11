from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class OrderCreate(BaseModel):
    customer_id: UUID
    external_order_id: str = Field(min_length=1, max_length=255)
    status: str = Field(min_length=1, max_length=50)


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_id: UUID = Field(validation_alias="id")
    customer_id: UUID
    external_order_id: str
    status: str
    created_at: datetime
