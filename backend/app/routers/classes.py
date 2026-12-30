from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from backend.app.core.dependencies import require_admin, require_staff
from backend.app.database.session import get_db
from backend.app.models.identity import User
from backend.app.schemas.attendance import (
    ClassSessionCreate,
    ClassSessionPublic,
    ClassSessionStatusUpdate
)
from backend.app.services import classes as service


router = APIRouter(
    prefix="/api/v1/class-sessions",
    tags=["Class Sessions"]
)

Db = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[ClassSessionPublic])
def list_class_sessions(
    db: Db,
    staff: Annotated[User, Depends(require_staff)],
    starts_from: AwareDatetime | None = None,
    starts_to: AwareDatetime | None = None
):

    return service.list_sessions(db, staff, starts_from, starts_to)


@router.post(
    "",
    response_model=ClassSessionPublic,
    status_code=status.HTTP_201_CREATED
)
def create_class_session(
    data: ClassSessionCreate,
    db: Db,
    staff: Annotated[User, Depends(require_staff)]
):

    return service.create_session(db, staff, data)


@router.patch(
    "/{session_id}/status",
    response_model=ClassSessionPublic
)
def update_class_session_status(
    session_id: UUID,
    data: ClassSessionStatusUpdate,
    db: Db,
    admin: Annotated[User, Depends(require_admin)]
):

    return service.set_session_status(db, admin, session_id, data.status)
