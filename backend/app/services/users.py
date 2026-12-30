from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.exceptions import (
    ConflictError,
    InvalidOperationError,
    NotFoundError
)
from backend.app.models.academic import StudentEnrollment
from backend.app.models.attendance import ClassSession
from backend.app.models.enums import UserRole
from backend.app.models.identity import (
    Department,
    Faculty,
    Student,
    User
)
from backend.app.schemas.users import (
    DepartmentCreate,
    FacultyCreate,
    StudentCreate
)
from backend.app.services.common import (
    add_audit_log,
    flush_or_conflict
)


# ---------- Shared helpers ----------

def get_department(db: Session, department_id: UUID) -> Department:

    department = db.get(Department, department_id)

    if department is None:
        raise NotFoundError("Department not found")

    return department


def get_linkable_user(
    db: Session,
    user_id: UUID,
    required_role: UserRole
) -> User:
    """Find a login account and check it can own this profile."""

    user = get_user(db, user_id)

    if user.role != required_role:
        raise InvalidOperationError(
            f"This account has the role '{user.role.value}', "
            f"but '{required_role.value}' is required"
        )

    if not user.is_active:
        raise InvalidOperationError("This account is deactivated")

    return user


# ---------- User accounts ----------

def get_user(db: Session, user_id: UUID) -> User:

    user = db.get(User, user_id)

    if user is None:
        raise NotFoundError("User not found")

    return user


def list_users(
    db: Session,
    role: UserRole | None,
    is_active: bool | None,
    limit: int,
    offset: int
) -> list[User]:

    statement = select(User)

    if role is not None:
        statement = statement.where(User.role == role)

    if is_active is not None:
        statement = statement.where(User.is_active == is_active)

    statement = (
        statement
        .order_by(User.created_at, User.id)
        .limit(limit)
        .offset(offset)
    )

    return list(db.scalars(statement))


def set_user_status(
    db: Session,
    actor: User,
    user_id: UUID,
    is_active: bool
) -> User:

    user = get_user(db, user_id)

    if user.id == actor.id and not is_active:
        raise InvalidOperationError(
            "You cannot deactivate your own account"
        )

    if user.is_active == is_active:
        return user

    add_audit_log(
        db,
        actor,
        action="user.activated" if is_active else "user.deactivated",
        entity_type="user",
        entity_id=user.id,
        old_data={"is_active": user.is_active},
        new_data={"is_active": is_active}
    )

    user.is_active = is_active

    db.commit()

    return user


# ---------- Departments ----------

def list_departments(db: Session) -> list[Department]:

    return list(
        db.scalars(select(Department).order_by(Department.code))
    )


def create_department(
    db: Session,
    actor: User,
    data: DepartmentCreate
) -> Department:

    message = "Department code already exists"

    if db.scalar(
        select(Department).where(Department.code == data.code)
    ):
        raise ConflictError(message)

    department = Department(**data.model_dump())

    db.add(department)
    flush_or_conflict(db, message)

    add_audit_log(
        db,
        actor,
        action="department.created",
        entity_type="department",
        entity_id=department.id,
        new_data=data.model_dump(mode="json")
    )

    db.commit()

    return department


# ---------- Faculty profiles ----------

def create_faculty(
    db: Session,
    actor: User,
    data: FacultyCreate
) -> Faculty:

    get_linkable_user(db, data.user_id, UserRole.FACULTY)
    get_department(db, data.department_id)

    if db.scalar(
        select(Faculty).where(Faculty.user_id == data.user_id)
    ):
        raise ConflictError("This account already has a faculty profile")

    if db.scalar(
        select(Faculty).where(
            Faculty.employee_code == data.employee_code
        )
    ):
        raise ConflictError("Employee code already exists")

    faculty = Faculty(**data.model_dump())

    db.add(faculty)
    flush_or_conflict(db, "Faculty profile already exists")

    add_audit_log(
        db,
        actor,
        action="faculty.created",
        entity_type="faculty",
        entity_id=faculty.id,
        new_data=data.model_dump(mode="json")
    )

    db.commit()

    return faculty


def list_faculty(db: Session) -> list[Faculty]:

    return list(
        db.scalars(select(Faculty).order_by(Faculty.full_name))
    )


def get_faculty_for_user(db: Session, user: User) -> Faculty:

    faculty = db.scalar(
        select(Faculty).where(Faculty.user_id == user.id)
    )

    if faculty is None:
        raise NotFoundError("Faculty profile has not been created yet")

    return faculty


# ---------- Student profiles ----------

def ensure_student_account_is_free(db: Session, user_id: UUID) -> None:

    if db.scalar(select(Student).where(Student.user_id == user_id)):
        raise ConflictError("This account already has a student profile")


def create_student(
    db: Session,
    actor: User,
    data: StudentCreate
) -> Student:

    get_department(db, data.department_id)

    if data.user_id is not None:
        get_linkable_user(db, data.user_id, UserRole.STUDENT)
        ensure_student_account_is_free(db, data.user_id)

    if db.scalar(
        select(Student).where(Student.roll_number == data.roll_number)
    ):
        raise ConflictError("Roll number already exists")

    student = Student(**data.model_dump())

    db.add(student)
    flush_or_conflict(db, "Student profile already exists")

    add_audit_log(
        db,
        actor,
        action="student.created",
        entity_type="student",
        entity_id=student.id,
        new_data=data.model_dump(mode="json")
    )

    db.commit()

    return student


def link_student_account(
    db: Session,
    actor: User,
    student_id: UUID,
    user_id: UUID
) -> Student:

    # with_for_update locks the row, so two admins cannot
    # link two different accounts to one student at the same time.
    student = db.scalar(
        select(Student)
        .where(Student.id == student_id)
        .with_for_update()
    )

    if student is None:
        raise NotFoundError("Student not found")

    if student.user_id is not None:
        raise ConflictError("This student already has a linked account")

    get_linkable_user(db, user_id, UserRole.STUDENT)
    ensure_student_account_is_free(db, user_id)

    student.user_id = user_id
    flush_or_conflict(db, "This account already has a student profile")

    add_audit_log(
        db,
        actor,
        action="student.account_linked",
        entity_type="student",
        entity_id=student.id,
        old_data={"user_id": None},
        new_data={"user_id": str(user_id)}
    )

    db.commit()

    return student


def list_students(
    db: Session,
    current_user: User,
    department_id: UUID | None,
    limit: int,
    offset: int
) -> list[Student]:

    statement = select(Student)

    # Faculty only see students from the sections they teach.
    if current_user.role == UserRole.FACULTY:

        my_sections = (
            select(ClassSession.section_id)
            .join(Faculty, Faculty.id == ClassSession.faculty_id)
            .where(Faculty.user_id == current_user.id)
        )

        statement = statement.where(
            Student.id.in_(
                select(StudentEnrollment.student_id).where(
                    StudentEnrollment.section_id.in_(my_sections)
                )
            )
        )

    if department_id is not None:
        statement = statement.where(
            Student.department_id == department_id
        )

    statement = (
        statement
        .order_by(Student.roll_number)
        .limit(limit)
        .offset(offset)
    )

    return list(db.scalars(statement))


def get_student_for_user(db: Session, user: User) -> Student:

    student = db.scalar(
        select(Student).where(Student.user_id == user.id)
    )

    if student is None:
        raise NotFoundError("Student profile has not been created yet")

    return student
