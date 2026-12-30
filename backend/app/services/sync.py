"""The synchronization engine (server side).

A device sends a list of operations. Each one is handled on its own,
so one bad operation never blocks the others.

Three rules keep the data correct:

1. Idempotency. Every operation has a UUID made by the device. If the
   same operation arrives again, we return the answer we saved the
   first time and change nothing.

2. Conflict detection. The device sends the version it saw. If the
   record has a newer version now, somebody else changed it, so we
   report a conflict instead of overwriting.

3. Transactional outbox. The attendance change and the message for the
   ERP are saved in one transaction. Either both exist or neither does.
"""

import hashlib
import json
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.models.academic import (
    Section,
    StudentEnrollment,
    Subject
)
from backend.app.models.attendance import AttendanceRecord, ClassSession
from backend.app.models.enums import SessionStatus, SyncStatus, UserRole
from backend.app.models.identity import Faculty, Student, User
from backend.app.models.synchronization import ERPOutbox, SyncOperation
from backend.app.schemas.attendance import (
    AttendanceOperation,
    OperationResult
)
from backend.app.services.common import add_audit_log


REUSED_ID_MESSAGE = "This operation id was already used for another change"


def hash_operation(operation: AttendanceOperation) -> str:

    text = json.dumps(operation.model_dump(mode="json"), sort_keys=True)

    return hashlib.sha256(text.encode()).hexdigest()


def rejected(operation_id: UUID, message: str) -> OperationResult:

    return OperationResult(
        operation_id=operation_id,
        result=SyncStatus.REJECTED,
        message=message
    )


def find_problem(
    db: Session,
    actor: User,
    session: ClassSession | None,
    student_id: UUID
) -> str | None:
    """Return why this person may not mark this student, or None."""

    if session is None:
        return "Class not found"

    if actor.role != UserRole.ADMIN:

        faculty = db.get(Faculty, session.faculty_id)

        if faculty.user_id != actor.id:
            return "Class not found"

        if session.status == SessionStatus.CLOSED:
            return "This class is closed. Ask an administrator to reopen it"

    if session.status == SessionStatus.CANCELLED:
        return "This class was cancelled"

    enrolled = db.scalar(
        select(StudentEnrollment.id).where(
            StudentEnrollment.section_id == session.section_id,
            StudentEnrollment.student_id == student_id
        )
    )

    if enrolled is None:
        return "Student is not enrolled in this section"

    return None


def add_to_outbox(
    db: Session, session: ClassSession, record: AttendanceRecord
) -> None:

    student = db.get(Student, record.student_id)
    subject = db.get(Subject, session.subject_id)
    section = db.get(Section, session.section_id)

    db.add(
        ERPOutbox(
            attendance_id=record.id,
            attendance_version=record.version,
            payload={
                "attendance_id": str(record.id),
                "version": record.version,
                "roll_number": student.roll_number,
                "subject_code": subject.subject_code,
                "section": section.name,
                "class_starts_at": session.starts_at.astimezone(
                    timezone.utc
                ).isoformat(),
                "status": record.status.value
            }
        )
    )


def apply_operation(
    db: Session,
    actor: User,
    session: ClassSession,
    operation: AttendanceOperation
) -> OperationResult:

    record = db.scalar(
        select(AttendanceRecord)
        .where(
            AttendanceRecord.session_id == operation.session_id,
            AttendanceRecord.student_id == operation.student_id
        )
        .execution_options(populate_existing=True)
    )

    current_version = record.version if record else 0

    # Both sides already agree, so there is nothing to change.
    if record is not None and record.status == operation.status:

        return OperationResult(
            operation_id=operation.operation_id,
            result=SyncStatus.ACCEPTED,
            server_status=record.status,
            server_version=record.version
        )

    if operation.base_version != current_version:

        return OperationResult(
            operation_id=operation.operation_id,
            result=SyncStatus.CONFLICT,
            message="This record was changed by someone else",
            server_status=record.status if record else None,
            server_version=current_version
        )

    now = datetime.now(timezone.utc)
    old_data = None

    # A device clock can be wrong. Never store a time in the future.
    recorded_at = min(operation.recorded_at, now)

    if record is None:

        record = AttendanceRecord(
            session_id=operation.session_id,
            student_id=operation.student_id,
            recorded_by=actor.id,
            status=operation.status,
            version=1,
            recorded_at=recorded_at
        )

        db.add(record)

    else:

        old_data = {
            "status": record.status.value,
            "version": record.version
        }

        record.status = operation.status
        record.version += 1
        record.recorded_by = actor.id
        record.recorded_at = recorded_at
        record.updated_at = now

    db.flush()

    add_to_outbox(db, session, record)

    add_audit_log(
        db,
        actor,
        action="attendance.updated" if old_data else "attendance.created",
        entity_type="attendance",
        entity_id=record.id,
        old_data=old_data,
        new_data={
            "status": record.status.value,
            "version": record.version
        }
    )

    return OperationResult(
        operation_id=operation.operation_id,
        result=SyncStatus.ACCEPTED,
        server_status=record.status,
        server_version=record.version
    )


def process_operation(
    db: Session, actor: User, operation: AttendanceOperation
) -> OperationResult:

    payload_hash = hash_operation(operation)

    # Lock the class row. Two requests for the same class now wait for
    # each other, so they cannot both read version 1 and both write 2.
    session = db.scalar(
        select(ClassSession)
        .where(ClassSession.id == operation.session_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    previous = db.scalar(
        select(SyncOperation)
        .where(SyncOperation.operation_id == operation.operation_id)
        .execution_options(populate_existing=True)
    )

    if previous is not None:

        same_request = (
            previous.actor_id == actor.id
            and previous.payload_hash == payload_hash
        )

        saved_answer = previous.response_data

        db.commit()

        if not same_request:
            return rejected(operation.operation_id, REUSED_ID_MESSAGE)

        return OperationResult.model_validate(saved_answer)

    problem = find_problem(db, actor, session, operation.student_id)

    if problem:
        result = rejected(operation.operation_id, problem)

    else:
        result = apply_operation(db, actor, session, operation)

    db.add(
        SyncOperation(
            operation_id=operation.operation_id,
            actor_id=actor.id,
            payload_hash=payload_hash,
            status=result.result,
            response_data=result.model_dump(mode="json")
        )
    )

    db.commit()

    return result


def process_batch(
    db: Session, actor: User, operations: list[AttendanceOperation]
) -> list[OperationResult]:

    results = []

    for operation in operations:

        try:
            results.append(process_operation(db, actor, operation))

        except IntegrityError:
            # The same id arrived at the same moment for another class.
            db.rollback()
            results.append(
                rejected(operation.operation_id, REUSED_ID_MESSAGE)
            )

    return results
