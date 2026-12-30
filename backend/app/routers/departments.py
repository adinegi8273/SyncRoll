from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.app.core.dependencies import get_current_user, require_admin
from backend.app.database.session import get_db
from backend.app.models.identity import User
from backend.app.schemas.users import DepartmentCreate, DepartmentPublic
from backend.app.services import users as service


router = APIRouter(
    prefix="/api/v1/departments",
    tags=["Departments"]
)


@router.post(
    "",
    response_model=DepartmentPublic,
    status_code=status.HTTP_201_CREATED
)
def create_department(
    data: DepartmentCreate,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)]
):

    return service.create_department(db, admin, data)


@router.get("", response_model=list[DepartmentPublic])
def list_departments(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)]
):

    return service.list_departments(db)
