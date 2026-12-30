from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, UploadFile, status
from sqlalchemy.orm import Session

from backend.app.core.dependencies import (
    require_admin,
    require_faculty,
    require_staff,
    require_student
)
from backend.app.database.session import get_db
from backend.app.models.identity import User
from backend.app.schemas.academic import RosterImportResult
from backend.app.schemas.users import (
    FacultyCreate,
    FacultyPublic,
    StudentAccountLink,
    StudentCreate,
    StudentPublic
)
from backend.app.services import users as service
from backend.app.services.roster import MAX_ROSTER_BYTES, import_roster


router = APIRouter(prefix="/api/v1")


@router.post(
    "/faculty",
    response_model=FacultyPublic,
    status_code=status.HTTP_201_CREATED,
    tags=["Faculty"]
)
def create_faculty(
    data: FacultyCreate,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)]
):

    return service.create_faculty(db, admin, data)


@router.get(
    "/faculty",
    response_model=list[FacultyPublic],
    tags=["Faculty"]
)
def list_faculty(
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)]
):

    return service.list_faculty(db)


@router.get(
    "/faculty/me",
    response_model=FacultyPublic,
    tags=["Faculty"]
)
def read_my_faculty_profile(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_faculty)]
):

    return service.get_faculty_for_user(db, current_user)


@router.post(
    "/students",
    response_model=StudentPublic,
    status_code=status.HTTP_201_CREATED,
    tags=["Students"]
)
def create_student(
    data: StudentCreate,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)]
):

    return service.create_student(db, admin, data)


@router.post(
    "/students/import",
    response_model=RosterImportResult,
    tags=["Students"]
)
def import_students(
    file: UploadFile,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
    section_id: UUID | None = None
):
    """CSV columns: roll_number, full_name, department_code."""

    content = file.file.read(MAX_ROSTER_BYTES + 1)

    return import_roster(db, admin, content, section_id)


@router.get(
    "/students",
    response_model=list[StudentPublic],
    tags=["Students"]
)
def list_students(
    db: Annotated[Session, Depends(get_db)],
    staff: Annotated[User, Depends(require_staff)],
    department_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0
):

    return service.list_students(
        db, staff, department_id, limit, offset
    )


@router.get(
    "/students/me",
    response_model=StudentPublic,
    tags=["Students"]
)
def read_my_student_profile(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_student)]
):

    return service.get_student_for_user(db, current_user)


@router.patch(
    "/students/{student_id}/account",
    response_model=StudentPublic,
    tags=["Students"]
)
def link_student_account(
    student_id: UUID,
    data: StudentAccountLink,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)]
):

    return service.link_student_account(
        db, admin, student_id, data.user_id
    )
