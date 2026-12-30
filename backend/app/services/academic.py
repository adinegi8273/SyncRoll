from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.app.core.exceptions import NotFoundError
from backend.app.models.academic import (
    AcademicTerm,
    Section,
    StudentEnrollment,
    Subject
)
from backend.app.models.attendance import ClassSession
from backend.app.models.enums import UserRole
from backend.app.models.identity import Faculty, Student, User
from backend.app.schemas.academic import (
    SectionCreate,
    SubjectCreate,
    TermCreate
)
from backend.app.services.common import (
    add_audit_log,
    flush_or_conflict
)
from backend.app.services.users import get_department


def save_new(db: Session, actor: User, entity, data, message: str):
    """Insert one academic record together with its audit row."""

    db.add(entity)
    flush_or_conflict(db, message)

    name = type(entity).__name__.lower()

    add_audit_log(
        db,
        actor,
        action=f"{name}.created",
        entity_type=name,
        entity_id=entity.id,
        new_data=data.model_dump(mode="json")
    )

    db.commit()

    return entity


# ---------- Terms, subjects and sections ----------

def list_terms(db: Session) -> list[AcademicTerm]:

    return list(
        db.scalars(
            select(AcademicTerm).order_by(AcademicTerm.start_date.desc())
        )
    )


def create_term(
    db: Session, actor: User, data: TermCreate
) -> AcademicTerm:

    return save_new(
        db, actor, AcademicTerm(**data.model_dump()), data,
        "Term name already exists"
    )


def list_subjects(db: Session) -> list[Subject]:

    return list(
        db.scalars(select(Subject).order_by(Subject.subject_code))
    )


def create_subject(
    db: Session, actor: User, data: SubjectCreate
) -> Subject:

    get_department(db, data.department_id)

    return save_new(
        db, actor, Subject(**data.model_dump()), data,
        "Subject code already exists"
    )


def list_sections(db: Session) -> list[Section]:

    return list(db.scalars(select(Section).order_by(Section.name)))


def create_section(
    db: Session, actor: User, data: SectionCreate
) -> Section:

    get_department(db, data.department_id)

    if db.get(AcademicTerm, data.term_id) is None:
        raise NotFoundError("Term not found")

    return save_new(
        db, actor, Section(**data.model_dump()), data,
        "This section already exists in this term"
    )


def get_section(db: Session, section_id: UUID) -> Section:

    section = db.get(Section, section_id)

    if section is None:
        raise NotFoundError("Section not found")

    return section


def get_visible_section(
    db: Session, current_user: User, section_id: UUID
) -> Section:
    """Faculty can only open the sections they teach.

    Other sections give 404 instead of 403, so the response does
    not reveal which section ids exist.
    """

    section = get_section(db, section_id)

    if current_user.role == UserRole.ADMIN:
        return section

    teaches = db.scalar(
        select(ClassSession.id)
        .join(Faculty, Faculty.id == ClassSession.faculty_id)
        .where(
            ClassSession.section_id == section_id,
            Faculty.user_id == current_user.id
        )
        .limit(1)
    )

    if teaches is None:
        raise NotFoundError("Section not found")

    return section


# ---------- Enrollment ----------

def list_section_students(db: Session, section_id: UUID) -> list[Student]:

    return list(
        db.scalars(
            select(Student)
            .join(
                StudentEnrollment,
                StudentEnrollment.student_id == Student.id
            )
            .where(StudentEnrollment.section_id == section_id)
            .order_by(Student.roll_number)
        )
    )


def add_enrollments(
    db: Session, section_id: UUID, student_ids: set[UUID]
) -> int:
    """Enroll students, skipping those already in the section."""

    if not student_ids:
        return 0

    added = db.scalars(
        insert(StudentEnrollment)
        .values([
            {"student_id": student_id, "section_id": section_id}
            for student_id in student_ids
        ])
        .on_conflict_do_nothing()
        .returning(StudentEnrollment.id)
    )

    return len(added.all())


def enroll_students(
    db: Session,
    actor: User,
    section_id: UUID,
    student_ids: list[UUID]
) -> dict[str, int]:

    get_section(db, section_id)

    wanted = set(student_ids)

    found = set(
        db.scalars(select(Student.id).where(Student.id.in_(wanted)))
    )

    if found != wanted:
        raise NotFoundError("One or more students were not found")

    added = add_enrollments(db, section_id, wanted)

    if added:
        add_audit_log(
            db,
            actor,
            action="section.students_enrolled",
            entity_type="section",
            entity_id=section_id,
            new_data={"count": added}
        )

    db.commit()

    return {"enrolled": added, "already_enrolled": len(wanted) - added}


def remove_enrollment(
    db: Session, actor: User, section_id: UUID, student_id: UUID
) -> None:
    """Past attendance stays. Only the section membership ends."""

    removed = db.execute(
        delete(StudentEnrollment).where(
            StudentEnrollment.section_id == section_id,
            StudentEnrollment.student_id == student_id
        )
    )

    if removed.rowcount == 0:
        raise NotFoundError("Student is not in this section")

    add_audit_log(
        db,
        actor,
        action="section.student_removed",
        entity_type="section",
        entity_id=section_id,
        old_data={"student_id": str(student_id)}
    )

    db.commit()
