from datetime import date
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.app.schemas.users import code_field, name_field


class TermCreate(BaseModel):

    name: Annotated[str, name_field(100)]
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def check_dates(self):

        if self.end_date < self.start_date:
            raise ValueError("end_date must not be before start_date")

        return self


class TermPublic(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    start_date: date
    end_date: date


class SubjectCreate(BaseModel):

    department_id: UUID
    subject_code: Annotated[str, code_field(30)]
    name: Annotated[str, name_field(150)]


class SubjectPublic(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    department_id: UUID
    subject_code: str
    name: str


class SectionCreate(BaseModel):

    department_id: UUID
    term_id: UUID
    name: Annotated[str, code_field(50)]


class SectionPublic(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    department_id: UUID
    term_id: UUID
    name: str


class EnrollmentCreate(BaseModel):

    student_ids: Annotated[list[UUID], Field(min_length=1, max_length=500)]


class EnrollmentResult(BaseModel):

    enrolled: int
    already_enrolled: int


class RosterImportResult(BaseModel):

    created: int
    existing: int
    enrolled: int
