from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints


def code_field(max_length: int):
    """Trim spaces and convert to capitals, so ' cse ' becomes 'CSE'."""

    return StringConstraints(
        strip_whitespace=True,
        to_upper=True,
        min_length=1,
        max_length=max_length
    )


def name_field(max_length: int):

    return StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=max_length
    )


class UserStatusUpdate(BaseModel):

    is_active: bool


class DepartmentCreate(BaseModel):

    name: Annotated[str, name_field(100)]
    code: Annotated[str, code_field(20)]


class DepartmentPublic(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str


class FacultyCreate(BaseModel):

    user_id: UUID
    department_id: UUID
    employee_code: Annotated[str, code_field(30)]
    full_name: Annotated[str, name_field(150)]


class FacultyPublic(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    department_id: UUID
    employee_code: str
    full_name: str


class StudentCreate(BaseModel):

    # Optional: a student can be imported before they get a login.
    user_id: UUID | None = None
    department_id: UUID
    roll_number: Annotated[str, code_field(30)]
    full_name: Annotated[str, name_field(150)]


class StudentAccountLink(BaseModel):

    user_id: UUID


class StudentPublic(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID | None
    department_id: UUID
    roll_number: str
    full_name: str
