import csv
import io
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.exceptions import InvalidOperationError
from backend.app.models.identity import Department, Student, User
from backend.app.schemas.users import StudentCreate
from backend.app.services.academic import add_enrollments, get_section
from backend.app.services.common import (
    add_audit_log,
    flush_or_conflict
)


MAX_ROSTER_BYTES = 1_000_000

COLUMNS = {"roll_number", "full_name", "department_code"}


def import_roster(
    db: Session,
    actor: User,
    content: bytes,
    section_id: UUID | None
) -> dict[str, int]:
    """Create students from a CSV file. All rows succeed or none do."""

    if len(content) > MAX_ROSTER_BYTES:
        raise InvalidOperationError("The file is larger than 1 MB")

    try:
        # utf-8-sig also removes the hidden mark Excel adds.
        reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
        rows = list(reader)

    except (UnicodeDecodeError, csv.Error) as exc:
        raise InvalidOperationError(
            "Save the file as CSV UTF-8 and try again"
        ) from exc

    if not COLUMNS <= set(reader.fieldnames or []):
        raise InvalidOperationError(
            "The first line must have these columns: "
            "roll_number, full_name, department_code"
        )

    if section_id is not None:
        get_section(db, section_id)

    departments = {
        department.code: department.id
        for department in db.scalars(select(Department))
    }

    students: dict[str, StudentCreate] = {}
    problems: list[str] = []

    for line, row in enumerate(rows, start=2):

        code = (row["department_code"] or "").strip().upper()

        if code not in departments:
            problems.append(f"line {line}: unknown department '{code}'")
            continue

        try:
            student = StudentCreate(
                department_id=departments[code],
                roll_number=row["roll_number"] or "",
                full_name=row["full_name"] or ""
            )

        except ValidationError:
            problems.append(f"line {line}: roll number or name is not valid")
            continue

        if student.roll_number in students:
            problems.append(
                f"line {line}: {student.roll_number} appears twice"
            )
            continue

        students[student.roll_number] = student

    if problems:
        more = f" (and {len(problems) - 5} more)" if len(problems) > 5 else ""
        raise InvalidOperationError("; ".join(problems[:5]) + more)

    if not students:
        raise InvalidOperationError("The file has no students")

    existing = {
        student.roll_number: student.id
        for student in db.scalars(
            select(Student).where(Student.roll_number.in_(students))
        )
    }

    new_students = [
        Student(**data.model_dump())
        for roll_number, data in students.items()
        if roll_number not in existing
    ]

    db.add_all(new_students)
    flush_or_conflict(db, "A student in this file was just added. Try again")

    enrolled = 0

    if section_id is not None:
        enrolled = add_enrollments(
            db,
            section_id,
            {student.id for student in new_students} | set(existing.values())
        )

    result = {
        "created": len(new_students),
        "existing": len(existing),
        "enrolled": enrolled
    }

    add_audit_log(
        db,
        actor,
        action="students.imported",
        entity_type="section" if section_id else "student",
        entity_id=section_id,
        new_data=result
    )

    db.commit()

    return result
