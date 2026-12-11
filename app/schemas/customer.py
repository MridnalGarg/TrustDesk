from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class CustomerCreate(BaseModel):
    external_customer_id: str = Field(min_length=1, max_length=255)
    name: str = Field(min_length=1, max_length=255)
    email: EmailStr | None = Field(default=None, max_length=320)


class CustomerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    email: EmailStr | None = Field(default=None, max_length=320)

    @model_validator(mode="after")
    def reject_null_name(self) -> "CustomerUpdate":
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("Field cannot be null: name")
        return self


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customer_id: UUID = Field(validation_alias="id")
    external_customer_id: str
    name: str
    email: str | None
