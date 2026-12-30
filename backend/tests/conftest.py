from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.core.security import create_access_token, hash_password
from backend.app.database.session import engine, get_db
from backend.app.main import app
from backend.app.models.enums import UserRole
from backend.app.models.identity import User


TEST_PASSWORD = "ExampleTestPassword123"
TEST_PASSWORD_HASH = hash_password(TEST_PASSWORD)


@pytest.fixture
def db():
    """Database session whose changes are always undone.

    Everything runs inside one outer transaction that we roll back,
    so tests never leave rows behind in syncroll_db.
    """

    with engine.connect() as connection:

        transaction = connection.begin()

        session = Session(
            bind=connection,
            autoflush=False,
            join_transaction_mode="create_savepoint"
        )

        try:
            yield session

        finally:
            session.close()
            transaction.rollback()


@pytest.fixture
def client(db):

    app.dependency_overrides[get_db] = lambda: db

    yield TestClient(app)

    app.dependency_overrides.clear()


@pytest.fixture
def make_user(db):

    def create(role: UserRole, is_active: bool = True) -> User:

        user = User(
            email=f"{role.value}-{uuid4().hex}@example.com",
            password_hash=TEST_PASSWORD_HASH,
            role=role,
            is_active=is_active
        )

        db.add(user)
        db.commit()

        return user

    return create


@pytest.fixture
def auth():
    """Return the Authorization header for a user."""

    def header(user: User) -> dict[str, str]:
        return {"Authorization": f"Bearer {create_access_token(user.id)}"}

    return header


@pytest.fixture
def admin(make_user):
    return make_user(UserRole.ADMIN)
