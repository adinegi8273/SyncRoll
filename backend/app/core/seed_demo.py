"""Adds demo data, so the app has something to show.

Run:  python -m backend.app.core.seed_demo

Running it again adds classes for today, if there are none.

Everything is created inside a separate department called DEMO.
It needs an active administrator (see create_admin.py).
"""

import secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.demo_accounts import STUDENT_EMAIL, TEACHER_EMAIL
from backend.app.core.security import hash_password
from backend.app.database.session import SessionLocal
from backend.app.models.academic import (
    AcademicTerm,
    Section,
    StudentEnrollment,
    Subject
)
from backend.app.models.attendance import ClassSession
from backend.app.models.enums import AttendanceStatus, UserRole
from backend.app.models.identity import (
    Department,
    Faculty,
    Student,
    User
)
from backend.app.schemas.attendance import AttendanceOperation
from backend.app.services.sync import process_batch


NAMES = [
    "Aarav Joshi", "Ananya Rawat", "Bhavya Pant", "Diya Bisht",
    "Harsh Thapa", "Ishita Semwal", "Karan Mehra", "Meera Nautiyal",
    "Nikhil Arora", "Pooja Kandpal", "Rohan Gusain", "Tanvi Dobhal"
]


def create_demo(db: Session, admin: User, password: str) -> None:

    password_hash = hash_password(password)

    now = datetime.now(timezone.utc)
    today = now.date()

    teacher_user = User(
        email=TEACHER_EMAIL,
        password_hash=password_hash,
        role=UserRole.FACULTY
    )
    student_user = User(
        email=STUDENT_EMAIL,
        password_hash=password_hash,
        role=UserRole.STUDENT
    )
    department = Department(name="Demo department", code="DEMO")
    term = AcademicTerm(
        name="Demo term",
        start_date=today - timedelta(days=30),
        end_date=today + timedelta(days=120)
    )

    db.add_all([teacher_user, student_user, department, term])
    db.flush()

    teacher = Faculty(
        user_id=teacher_user.id,
        department_id=department.id,
        employee_code="DEMO-T1",
        full_name="Demo Teacher"
    )
    subjects = [
        Subject(
            department_id=department.id, subject_code=code, name=name
        )
        for code, name in [
            ("DEMO-DBMS", "Database Management"),
            ("DEMO-CN", "Computer Networks")
        ]
    ]
    section = Section(
        department_id=department.id, term_id=term.id, name="DEMO CSE A"
    )
    students = [
        Student(
            department_id=department.id,
            roll_number=f"DEMO{number:03}",
            full_name=name,
            user_id=student_user.id if number == 1 else None
        )
        for number, name in enumerate(NAMES, start=1)
    ]

    db.add_all([teacher, *subjects, section, *students])
    db.flush()

    db.add_all([
        StudentEnrollment(student_id=student.id, section_id=section.id)
        for student in students
    ])

    # Classes from 5 days ago until tomorrow, on the full hour.
    hour = now.replace(minute=0, second=0, microsecond=0)

    sessions = [
        ClassSession(
            faculty_id=teacher.id,
            subject_id=subject.id,
            section_id=section.id,
            starts_at=hour + timedelta(days=day, hours=position),
            ends_at=hour + timedelta(days=day, hours=position + 1)
        )
        for day in range(-5, 2)
        for position, subject in enumerate(subjects)
    ]
    db.add_all(sessions)
    db.commit()

    operations = [
        AttendanceOperation(
            operation_id=uuid4(),
            session_id=session.id,
            student_id=student.id,
            # A fixed pattern that gives some students a shortage.
            status=(
                AttendanceStatus.ABSENT
                if (row * 3 + column) % (3 + row % 5) == 0
                else AttendanceStatus.PRESENT
            ),
            base_version=0,
            recorded_at=session.starts_at
        )
        for column, session in enumerate(sessions)
        if session.starts_at.date() < today
        for row, student in enumerate(students)
    ]
    process_batch(db, admin, operations)


def add_todays_classes(db: Session) -> int:
    """Keeps an old demo useful: a visitor always finds classes today."""

    old_sessions = db.execute(
        select(
            ClassSession.faculty_id,
            ClassSession.subject_id,
            ClassSession.section_id
        )
        .join(Section, Section.id == ClassSession.section_id)
        .join(Department, Department.id == Section.department_id)
        .where(Department.code == "DEMO")
        .distinct()
        .order_by(ClassSession.subject_id)
    ).all()

    now = datetime.now(timezone.utc)
    hour = now.replace(minute=0, second=0, microsecond=0)

    recent = db.scalar(
        select(ClassSession.id)
        .join(Section, Section.id == ClassSession.section_id)
        .join(Department, Department.id == Section.department_id)
        .where(
            Department.code == "DEMO",
            ClassSession.starts_at >= now - timedelta(hours=12),
            ClassSession.starts_at <= now + timedelta(hours=12)
        )
        .limit(1)
    )

    if recent is not None:
        return 0

    for position, (faculty_id, subject_id, section_id) in enumerate(
        old_sessions
    ):
        db.add(
            ClassSession(
                faculty_id=faculty_id,
                subject_id=subject_id,
                section_id=section_id,
                starts_at=hour + timedelta(hours=position),
                ends_at=hour + timedelta(hours=position + 1)
            )
        )

    db.commit()

    return len(old_sessions)


def find_admin(db: Session) -> User | None:

    return db.scalar(
        select(User)
        .where(User.role == UserRole.ADMIN, User.is_active)
        .limit(1)
    )


def demo_exists(db: Session) -> bool:

    return db.scalar(
        select(Department.id).where(Department.code == "DEMO")
    ) is not None


def main():

    with SessionLocal() as db:

        admin = find_admin(db)

        if admin is None:
            print("Create an administrator first.")
            return

        if demo_exists(db):
            added = add_todays_classes(db)
            print(f"The demo data already exists. New classes: {added}")
            return

        password = secrets.token_urlsafe(12)
        create_demo(db, admin, password)

    print("Demo data created. Both accounts use this password:")
    print(f"  Password: {password}")
    print(f"  Teacher:  {TEACHER_EMAIL}")
    print(f"  Student:  {STUDENT_EMAIL}")
    print("Write the password down. It is not saved anywhere.")


if __name__ == "__main__":
    main()
