"""Small helpers shared by all services."""

from typing import Any
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.exceptions import ConflictError
from backend.app.models.identity import User
from backend.app.models.synchronization import AuditLog


def add_audit_log(
    db: Session,
    actor: User,
    action: str,
    entity_type: str,
    entity_id: UUID | None,
    old_data: dict[str, Any] | None = None,
    new_data: dict[str, Any] | None = None
) -> None:

    db.add(
        AuditLog(
            user_id=actor.id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            old_data=old_data,
            new_data=new_data
        )
    )


def flush_or_conflict(db: Session, message: str) -> None:
    """Send pending changes to PostgreSQL without committing yet.

    If two requests race each other, the database unique constraint
    is the final protection. We turn that failure into a 409.
    """

    try:
        db.flush()

    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(message) from exc
