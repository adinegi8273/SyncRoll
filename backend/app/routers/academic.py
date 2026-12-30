from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.app.core.dependencies import require_admin, require_staff
from backend.app.database.session import get_db
from backend.app.models.identity import User
from backend.app.schemas.academic import (
    EnrollmentCreate,
    EnrollmentResult,
    SectionCreate,
    SectionPublic,
    SubjectCreate,
    SubjectPublic,
    TermCreate,
    TermPublic
)
from backend.app.schemas.users import StudentPublic
from backend.app.services import academic as service


router = APIRouter(prefix="/api/v1", tags=["Academics"])

Db = Annotated[Session, Depends(get_db)]
Admin = Annotated[User, Depends(require_admin)]
Staff = Annotated[User, Depends(require_staff)]


@router.get("/terms", response_model=list[TermPublic])
def list_terms(db: Db, staff: Staff):

    return service.list_terms(db)


@router.post(
    "/terms",
    response_model=TermPublic,
    status_code=status.HTTP_201_CREATED
)
def create_term(data: TermCreate, db: Db, admin: Admin):

    return service.create_term(db, admin, data)


@router.get("/subjects", response_model=list[SubjectPublic])
def list_subjects(db: Db, staff: Staff):

    return service.list_subjects(db)


@router.post(
    "/subjects",
    response_model=SubjectPublic,
    status_code=status.HTTP_201_CREATED
)
def create_subject(data: SubjectCreate, db: Db, admin: Admin):

    return service.create_subject(db, admin, data)


@router.get("/sections", response_model=list[SectionPublic])
def list_sections(db: Db, staff: Staff):

    return service.list_sections(db)


@router.post(
    "/sections",
    response_model=SectionPublic,
    status_code=status.HTTP_201_CREATED
)
def create_section(data: SectionCreate, db: Db, admin: Admin):

    return service.create_section(db, admin, data)


@router.get(
    "/sections/{section_id}/students",
    response_model=list[StudentPublic]
)
def list_section_students(section_id: UUID, db: Db, staff: Staff):

    service.get_visible_section(db, staff, section_id)

    return service.list_section_students(db, section_id)


@router.post(
    "/sections/{section_id}/students",
    response_model=EnrollmentResult
)
def enroll_students(
    section_id: UUID, data: EnrollmentCreate, db: Db, admin: Admin
):

    return service.enroll_students(db, admin, section_id, data.student_ids)


@router.delete(
    "/sections/{section_id}/students/{student_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def remove_enrollment(
    section_id: UUID, student_id: UUID, db: Db, admin: Admin
):

    service.remove_enrollment(db, admin, section_id, student_id)
