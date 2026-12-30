from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from backend.app.core.security import decode_access_token
from backend.app.database.session import get_db
from backend.app.models.identity import User
from backend.app.models.enums import UserRole


oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login"
)


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[Session, Depends(get_db)]
) -> User:

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired credentials",
        headers={"WWW-Authenticate": "Bearer"}
    )

    try:
        user_id = decode_access_token(token)

    except ValueError:
        raise credentials_exception

    user = db.get(User, user_id)

    if user is None or not user.is_active:
        raise credentials_exception

    return user


def require_roles(*allowed_roles: UserRole, detail: str):

    def check_role(
        current_user: Annotated[User, Depends(get_current_user)]
    ) -> User:

        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=detail
            )

        return current_user

    return check_role


require_admin = require_roles(
    UserRole.ADMIN,
    detail="Administrator access required"
)

require_faculty = require_roles(
    UserRole.FACULTY,
    detail="Faculty access required"
)

require_student = require_roles(
    UserRole.STUDENT,
    detail="Student access required"
)

require_staff = require_roles(
    UserRole.ADMIN,
    UserRole.FACULTY,
    detail="Administrator or faculty access required"
)
