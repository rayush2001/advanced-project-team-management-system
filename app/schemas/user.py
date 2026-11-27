
from datetime import datetime
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator
)


class RoleRead(BaseModel):
    id: int
    name: str
    description: str | None = None

    model_config = ConfigDict(from_attributes=True)


class UserRead(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    is_active: bool
    role: RoleRead
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserUpdate(BaseModel):
    full_name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100
    )

    email: EmailStr | None = None

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value):
        if value is not None:
            value = value.strip()

            if len(value) < 2:
                raise ValueError("Name must contain at least 2 characters")

        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        if value is not None:
            return value.lower()

        return value


class UserStatusUpdate(BaseModel):
    is_active: bool


class UserRoleUpdate(BaseModel):
    role_name: str = Field(min_length=2, max_length=50)


class UserListResponse(BaseModel):
    items: list[UserRead]
    total: int
    page: int
    page_size: int
