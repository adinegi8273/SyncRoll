from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.core.dependencies import require_admin
from backend.app.database.session import get_db
from backend.app.models.enums import UserRole
from backend.app.models.identity import User
from backend.app.schemas.auth import UserPublic
from backend.app.schemas.users import UserStatusUpdate
from backend.app.services import users as service


router = APIRouter(
    prefix="/api/v1/users",
    tags=["User Management"]
)


@router.get("", response_model=list[UserPublic])
def list_users(
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
    role: UserRole | None = None,
    is_active: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0
):

    return service.list_users(db, role, is_active, limit, offset)


@router.get("/{user_id}", response_model=UserPublic)
def read_user(
    user_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)]
):

    return service.get_user(db, user_id)


@router.patch("/{user_id}/status", response_model=UserPublic)
def update_user_status(
    user_id: UUID,
    data: UserStatusUpdate,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)]
):

    return service.set_user_status(db, admin, user_id, data.is_active)
