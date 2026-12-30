from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status
)

from fastapi.security import OAuth2PasswordRequestForm

from sqlalchemy.orm import Session

from backend.app.database.session import get_db

from backend.app.models.identity import User

from backend.app.schemas.auth import (
    DemoLogin,
    PasswordChange,
    UserCreate,
    UserPublic,
    Token
)

from backend.app.services.auth import (
    authenticate_user,
    change_password,
    create_user,
    DuplicateUserError
)

from backend.app.core.config import settings
from backend.app.core.demo_accounts import STUDENT_EMAIL, TEACHER_EMAIL
from backend.app.core.exceptions import InvalidOperationError

from backend.app.core.rate_limit import login_limiter

from backend.app.core.security import create_access_token

from backend.app.core.dependencies import (
    get_current_user,
    require_admin
)


router = APIRouter(
    prefix="/api/v1/auth",
    tags=["Authentication"]
)


@router.post(
    "/register",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED
)
def register(
    data: UserCreate,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)]
):

    try:
        return create_user(db, data)

    except DuplicateUserError:

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered"
        )


@router.post(
    "/login",
    response_model=Token
)
def login(
    request: Request,
    form_data: Annotated[
        OAuth2PasswordRequestForm,
        Depends()
    ],
    db: Annotated[Session, Depends(get_db)]
):

    address = request.client.host if request.client else "unknown"
    limit_key = f"{address}:{form_data.username.strip().lower()}"

    if login_limiter.is_blocked(limit_key):

        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed logins. Try again in 5 minutes"
        )

    user = authenticate_user(
        db,
        form_data.username,
        form_data.password
    )

    if user is None:

        login_limiter.add_failure(limit_key)

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"}
        )

    login_limiter.reset(limit_key)

    access_token = create_access_token(user.id)

    return Token(
        access_token=access_token
    )


@router.get(
    "/me",
    response_model=UserPublic
)
def read_current_user(
    current_user: Annotated[
        User,
        Depends(get_current_user)
    ]
):

    return current_user


@router.post(
    "/change-password",
    status_code=status.HTTP_204_NO_CONTENT
)
def update_password(
    data: PasswordChange,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)]
):

    # One visitor must not lock out all the others.
    if settings.demo_password is not None and current_user.email in (
        TEACHER_EMAIL, STUDENT_EMAIL
    ):
        raise InvalidOperationError(
            "The password of a demo account cannot be changed"
        )

    change_password(
        db,
        current_user,
        data.current_password.get_secret_value(),
        data.new_password.get_secret_value()
    )


@router.get("/demo", response_model=DemoLogin)
def read_demo_login():
    """The login page asks this, to show demo buttons on a public demo."""

    if settings.demo_password is None:
        return DemoLogin(enabled=False)

    return DemoLogin(
        enabled=True,
        password=settings.demo_password.get_secret_value(),
        teacher_email=TEACHER_EMAIL,
        student_email=STUDENT_EMAIL
    )
