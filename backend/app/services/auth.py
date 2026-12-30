from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.models.identity import User
from backend.app.schemas.auth import UserCreate

from backend.app.core.security import (
    hash_password,
    verify_password,
    DUMMY_HASH
)
from backend.app.core.exceptions import InvalidOperationError
from backend.app.services.common import add_audit_log


class DuplicateUserError(Exception):
    pass


def get_user_by_email(
    db: Session,
    email: str
) -> User | None:

    statement = select(User).where(
        User.email == email.strip().lower()
    )

    return db.scalar(statement)


def create_user(
    db: Session,
    data: UserCreate
) -> User:

    email = data.email.strip().lower()

    if get_user_by_email(db, email):
        raise DuplicateUserError("Email already registered")

    user = User(
        email=email,
        password_hash=hash_password(
            data.password.get_secret_value()
        ),
        role=data.role
    )

    db.add(user)

    try:
        db.commit()

    except IntegrityError as exc:
        db.rollback()
        raise DuplicateUserError(
            "Unable to create user; account may already exist"
        ) from exc

    db.refresh(user)

    return user


def authenticate_user(
    db: Session,
    email: str,
    password: str
) -> User | None:

    if len(password) > 128:
        return None

    user = get_user_by_email(db, email)

    if user is None:
        verify_password(password, DUMMY_HASH)
        return None

    if not verify_password(
        password,
        user.password_hash
    ):
        return None

    if not user.is_active:
        return None

    return user


def change_password(
    db: Session,
    user: User,
    current_password: str,
    new_password: str
) -> None:

    if not verify_password(current_password, user.password_hash):
        raise InvalidOperationError("Current password is not correct")

    user.password_hash = hash_password(new_password)

    add_audit_log(
        db,
        user,
        action="user.password_changed",
        entity_type="user",
        entity_id=user.id
    )

    db.commit()
