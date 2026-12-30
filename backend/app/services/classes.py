from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.exceptions import (
    InvalidOperationError,
    NotFoundError
)
from backend.app.models.academic import (
    Section,
    StudentEnrollment,
    Subject
)
from backend.app.models.attendance import AttendanceRecord, ClassSession
from backend.app.models.enums import SessionStatus, UserRole
from backend.app.models.identity import Faculty, Student, User
from backend.app.schemas.attendance import ClassSessionCreate
from backend.app.services.academic import get_section
from backend.app.services.common import (
    add_audit_log,
    flush_or_conflict
)
from backend.app.services.users import get_faculty_for_user


def describe_sessions(
    db: Session,
    faculty_id: UUID | None = None,
    session_id: UUID | None = None,
    starts_from: datetime | None = None,
    starts_to: datetime | None = None,
    limit: int = 500
) -> list[dict]:
    """Class sessions with readable subject, section and teacher names."""

    statement = (
        select(ClassSession, Faculty, Subject, Section)
        .join(Faculty, Faculty.id == ClassSession.faculty_id)
        .join(Subject, Subject.id == ClassSession.subject_id)
        .join(Section, Section.id == ClassSession.section_id)
        .order_by(ClassSession.starts_at.desc(), ClassSession.id)
        .limit(limit)
    )

    if faculty_id is not None:
        statement = statement.where(ClassSession.faculty_id == faculty_id)

    if session_id is not None:
        statement = statement.where(ClassSession.id == session_id)

    if starts_from is not None:
        statement = statement.where(ClassSession.starts_at >= starts_from)

    if starts_to is not None:
        statement = statement.where(ClassSession.starts_at <= starts_to)

    return [
        {
            "id": session.id,
            "faculty_id": faculty.id,
            "faculty_name": faculty.full_name,
            "subject_id": subject.id,
            "subject_code": subject.subject_code,
            "subject_name": subject.name,
            "section_id": section.id,
            "section_name": section.name,
            "starts_at": session.starts_at,
            "ends_at": session.ends_at,
            "status": session.status
        }
        for session, faculty, subject, section in db.execute(statement)
    ]


def list_sessions(
    db: Session,
    current_user: User,
    starts_from: datetime | None,
    starts_to: datetime | None
) -> list[dict]:

    faculty_id = None

    if current_user.role == UserRole.FACULTY:
        faculty_id = get_faculty_for_user(db, current_user).id

    return describe_sessions(
        db,
        faculty_id=faculty_id,
        starts_from=starts_from,
        starts_to=starts_to
    )


def create_session(
    db: Session, actor: User, data: ClassSessionCreate
) -> dict:

    faculty_id = data.faculty_id

    if actor.role == UserRole.FACULTY:

        own_id = get_faculty_for_user(db, actor).id

        if faculty_id not in (None, own_id):
            raise InvalidOperationError(
                "You can only schedule your own classes"
            )

        faculty_id = own_id

    if faculty_id is None:
        raise InvalidOperationError("Choose a faculty member")

    if db.get(Faculty, faculty_id) is None:
        raise NotFoundError("Faculty member not found")

    if db.get(Subject, data.subject_id) is None:
        raise NotFoundError("Subject not found")

    get_section(db, data.section_id)

    session = ClassSession(
        **data.model_dump(exclude={"faculty_id"}),
        faculty_id=faculty_id
    )

    db.add(session)
    flush_or_conflict(
        db,
        "This section already has this subject at this time"
    )

    add_audit_log(
        db,
        actor,
        action="class_session.created",
        entity_type="class_session",
        entity_id=session.id,
        new_data=data.model_dump(mode="json")
        | {"faculty_id": str(faculty_id)}
    )

    db.commit()

    return describe_sessions(db, session_id=session.id)[0]


def set_session_status(
    db: Session, actor: User, session_id: UUID, status: SessionStatus
) -> dict:

    # The sync engine locks the same row, so a class cannot be closed
    # in the middle of saving its attendance.
    session = db.scalar(
        select(ClassSession)
        .where(ClassSession.id == session_id)
        .with_for_update()
    )

    if session is None:
        raise NotFoundError("Class not found")

    if session.status != status:

        add_audit_log(
            db,
            actor,
            action="class_session.status_changed",
            entity_type="class_session",
            entity_id=session.id,
            old_data={"status": session.status.value},
            new_data={"status": status.value}
        )

        session.status = status

    db.commit()

    return describe_sessions(db, session_id=session_id)[0]


def build_offline_bundle(
    db: Session,
    current_user: User,
    starts_from: datetime,
    starts_to: datetime
) -> list[dict]:
    """Everything a teacher's device needs to work without internet."""

    faculty = get_faculty_for_user(db, current_user)

    sessions = describe_sessions(
        db,
        faculty_id=faculty.id,
        starts_from=starts_from,
        starts_to=starts_to
    )

    # One query for all rosters, instead of one query per class.
    rows = db.execute(
        select(
            ClassSession.id,
            Student.id,
            Student.roll_number,
            Student.full_name,
            AttendanceRecord.status,
            AttendanceRecord.version
        )
        .join(
            StudentEnrollment,
            StudentEnrollment.section_id == ClassSession.section_id
        )
        .join(Student, Student.id == StudentEnrollment.student_id)
        .outerjoin(
            AttendanceRecord,
            (AttendanceRecord.session_id == ClassSession.id)
            & (AttendanceRecord.student_id == Student.id)
        )
        .where(ClassSession.id.in_([item["id"] for item in sessions]))
        .order_by(Student.roll_number)
    )

    rosters: dict[UUID, list[dict]] = {item["id"]: [] for item in sessions}

    for session_id, student_id, roll_number, full_name, status, version in rows:

        rosters[session_id].append({
            "student_id": student_id,
            "roll_number": roll_number,
            "full_name": full_name,
            "status": status,
            "version": version or 0
        })

    return [item | {"roster": rosters[item["id"]]} for item in sessions]
