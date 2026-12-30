from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr
)

from backend.app.models.enums import UserRole


class UserCreate(BaseModel):

    email: EmailStr

    password: SecretStr = Field(
        min_length=15,
        max_length=128
    )

    role: UserRole


class PasswordChange(BaseModel):

    current_password: SecretStr = Field(max_length=128)

    new_password: SecretStr = Field(
        min_length=15,
        max_length=128
    )


class UserPublic(BaseModel):

    id: UUID
    email: EmailStr
    role: UserRole
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


class Token(BaseModel):

    access_token: str
    token_type: Literal["bearer"] = "bearer"


class DemoLogin(BaseModel):

    enabled: bool
    password: str | None = None
    teacher_email: str | None = None
    student_email: str | None = None
