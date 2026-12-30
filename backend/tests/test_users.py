from uuid import uuid4

import pytest
from pydantic import SecretStr
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.models.enums import UserRole
from backend.app.models.synchronization import AuditLog
from backend.app.routers import auth as auth_router
from backend.tests.conftest import TEST_PASSWORD


def unique_code(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex[:8]}".upper()


@pytest.fixture
def department(client, admin, auth):

    response = client.post(
        "/api/v1/departments",
        headers=auth(admin),
        json={"name": "Computer Science", "code": unique_code("CSE")}
    )

    assert response.status_code == 201

    return response.json()


@pytest.fixture
def add_student(client, admin, auth, department):

    def create(**changes):

        body = {
            "department_id": department["id"],
            "roll_number": unique_code("R"),
            "full_name": "Test Student"
        }

        return client.post(
            "/api/v1/students",
            headers=auth(admin),
            json=body | changes
        )

    return create


@pytest.fixture
def add_faculty(client, admin, auth, department):

    def create(user, **changes):

        body = {
            "user_id": str(user.id),
            "department_id": department["id"],
            "employee_code": unique_code("E"),
            "full_name": "Test Faculty"
        }

        return client.post(
            "/api/v1/faculty",
            headers=auth(admin),
            json=body | changes
        )

    return create


# ---------- Permissions ----------

ANY_ID = "00000000-0000-0000-0000-000000000000"

ADMIN, FACULTY, STUDENT = UserRole.ADMIN, UserRole.FACULTY, UserRole.STUDENT

PERMISSIONS = [
    ("POST", "/api/v1/auth/register", {ADMIN}),
    ("GET", "/api/v1/users", {ADMIN}),
    ("GET", f"/api/v1/users/{ANY_ID}", {ADMIN}),
    ("PATCH", f"/api/v1/users/{ANY_ID}/status", {ADMIN}),
    ("POST", "/api/v1/departments", {ADMIN}),
    ("GET", "/api/v1/departments", {ADMIN, FACULTY, STUDENT}),
    ("POST", "/api/v1/faculty", {ADMIN}),
    ("GET", "/api/v1/faculty/me", {FACULTY}),
    ("POST", "/api/v1/students", {ADMIN}),
    ("GET", "/api/v1/students", {ADMIN, FACULTY}),
    ("GET", "/api/v1/students/me", {STUDENT}),
    ("PATCH", f"/api/v1/students/{ANY_ID}/account", {ADMIN}),
]


@pytest.mark.parametrize("method, path, allowed", PERMISSIONS)
def test_permissions(client, make_user, auth, method, path, allowed):

    assert client.request(method, path).status_code == 401

    for role in UserRole:

        response = client.request(
            method, path, headers=auth(make_user(role))
        )

        # An allowed role may still get 404 or 422 here, because we
        # send no body. We only check who is stopped by the role check.
        assert (response.status_code == 403) == (role not in allowed)


# ---------- User accounts ----------

def test_list_users_filters_by_role(client, admin, auth, make_user):

    make_user(UserRole.FACULTY)

    response = client.get(
        "/api/v1/users?role=faculty", headers=auth(admin)
    )

    assert response.status_code == 200
    assert response.json()
    assert {user["role"] for user in response.json()} == {"faculty"}
    assert "password_hash" not in response.json()[0]


def test_deactivated_user_is_locked_out(client, admin, auth, make_user, db):

    user = make_user(UserRole.STUDENT)
    token = auth(user)

    login = {"username": user.email, "password": TEST_PASSWORD}
    url = f"/api/v1/users/{user.id}/status"

    assert client.get("/api/v1/auth/me", headers=token).status_code == 200

    response = client.patch(
        url, headers=auth(admin), json={"is_active": False}
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is False

    # The old token stops working immediately, and so does login.
    assert client.get("/api/v1/auth/me", headers=token).status_code == 401
    assert client.post("/api/v1/auth/login", data=login).status_code == 401

    client.patch(url, headers=auth(admin), json={"is_active": True})

    assert client.post("/api/v1/auth/login", data=login).status_code == 200

    actions = db.scalars(
        select(AuditLog.action).where(
            AuditLog.entity_id == user.id,
            AuditLog.user_id == admin.id
        )
    )

    assert set(actions) == {"user.deactivated", "user.activated"}


def test_admin_cannot_deactivate_self(client, admin, auth):

    response = client.patch(
        f"/api/v1/users/{admin.id}/status",
        headers=auth(admin),
        json={"is_active": False}
    )

    assert response.status_code == 400


# ---------- Departments ----------

def test_duplicate_department_code_is_rejected(
    client, admin, auth, department
):

    response = client.post(
        "/api/v1/departments",
        headers=auth(admin),
        json={"name": "Copy", "code": f" {department['code'].lower()} "}
    )

    assert response.status_code == 409


# ---------- Faculty ----------

def test_faculty_profile(client, auth, make_user, add_faculty):

    user = make_user(UserRole.FACULTY)

    before = client.get("/api/v1/faculty/me", headers=auth(user))
    assert before.status_code == 404

    created = add_faculty(user)
    assert created.status_code == 201

    mine = client.get("/api/v1/faculty/me", headers=auth(user))
    assert mine.json() == created.json()

    # One account can only have one profile.
    assert add_faculty(user).status_code == 409

    # Two people cannot share an employee code.
    duplicate = add_faculty(
        make_user(UserRole.FACULTY),
        employee_code=created.json()["employee_code"]
    )
    assert duplicate.status_code == 409


def test_faculty_profile_rejects_bad_accounts(make_user, add_faculty):

    student = make_user(UserRole.STUDENT)
    inactive = make_user(UserRole.FACULTY, is_active=False)

    assert add_faculty(student).status_code == 400
    assert add_faculty(inactive).status_code == 400
    assert add_faculty(student, user_id=ANY_ID).status_code == 404


# ---------- Students ----------

def test_student_can_be_linked_later(
    client, admin, auth, make_user, add_student
):

    student = add_student()
    assert student.status_code == 201
    assert student.json()["user_id"] is None

    url = f"/api/v1/students/{student.json()['id']}/account"
    user = make_user(UserRole.STUDENT)

    linked = client.patch(
        url, headers=auth(admin), json={"user_id": str(user.id)}
    )
    assert linked.status_code == 200

    mine = client.get("/api/v1/students/me", headers=auth(user))
    assert mine.json()["id"] == student.json()["id"]

    # A linked student cannot be moved to another account.
    other = make_user(UserRole.STUDENT)
    again = client.patch(
        url, headers=auth(admin), json={"user_id": str(other.id)}
    )
    assert again.status_code == 409

    # The same account cannot be used for a second student.
    assert add_student(user_id=str(user.id)).status_code == 409


def test_student_validation(make_user, add_student):

    first = add_student()

    duplicate = add_student(roll_number=first.json()["roll_number"])
    assert duplicate.status_code == 409

    faculty = make_user(UserRole.FACULTY)
    assert add_student(user_id=str(faculty.id)).status_code == 400

    assert add_student(department_id=ANY_ID).status_code == 404
    assert add_student(full_name="   ").status_code == 422


def test_login_is_blocked_after_many_failures(client, make_user):

    user = make_user(UserRole.STUDENT)
    wrong = {"username": user.email, "password": "WrongPassword12345"}

    for _ in range(10):
        response = client.post("/api/v1/auth/login", data=wrong)
        assert response.status_code == 401

    right = {"username": user.email, "password": TEST_PASSWORD}
    response = client.post("/api/v1/auth/login", data=right)

    assert response.status_code == 429


def test_change_password(client, auth, make_user):

    user = make_user(UserRole.FACULTY)
    url = "/api/v1/auth/change-password"
    new_password = "AnotherTestPassword456"

    wrong = client.post(
        url,
        headers=auth(user),
        json={"current_password": "nope", "new_password": new_password}
    )
    assert wrong.status_code == 400

    changed = client.post(
        url,
        headers=auth(user),
        json={
            "current_password": TEST_PASSWORD,
            "new_password": new_password
        }
    )
    assert changed.status_code == 204

    login = client.post(
        "/api/v1/auth/login",
        data={"username": user.email, "password": new_password}
    )
    assert login.status_code == 200


# ---------- Public demo ----------

def test_demo_login_is_off_by_default(client, monkeypatch):

    monkeypatch.setattr(settings, "demo_password", None)

    response = client.get("/api/v1/auth/demo")

    assert response.json()["enabled"] is False
    assert response.json()["password"] is None


def test_demo_password_cannot_be_changed(client, auth, make_user, monkeypatch):

    monkeypatch.setattr(settings, "demo_password", SecretStr(TEST_PASSWORD))

    # Use another address, because your database may have the real demo.
    user = make_user(UserRole.FACULTY)
    monkeypatch.setattr(auth_router, "TEACHER_EMAIL", user.email)

    response = client.post(
        "/api/v1/auth/change-password",
        headers=auth(user),
        json={
            "current_password": TEST_PASSWORD,
            "new_password": "AnotherTestPassword456"
        }
    )

    assert response.status_code == 400
