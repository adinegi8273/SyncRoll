from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.dependencies import require_admin
from backend.app.database.session import get_db
from backend.app.models.enums import OutboxStatus
from backend.app.models.identity import User
from backend.app.models.synchronization import AuditLog
from backend.app.schemas.attendance import (
    AuditLogPublic,
    OutboxItem,
    OutboxSummary
)
from backend.app.services import erp as service


router = APIRouter(prefix="/api/v1", tags=["Administration"])

Db = Annotated[Session, Depends(get_db)]
Admin = Annotated[User, Depends(require_admin)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.get("/erp/summary", response_model=OutboxSummary)
def read_outbox_summary(db: Db, admin: Admin):

    return service.outbox_summary(db)


@router.get("/erp/outbox", response_model=list[OutboxItem])
def list_outbox(
    db: Db,
    admin: Admin,
    status: OutboxStatus | None = None,
    limit: Limit = 50,
    offset: Offset = 0
):

    return service.list_outbox(db, status, limit, offset)


@router.post("/erp/outbox/{item_id}/retry", response_model=OutboxItem)
def retry_outbox_item(item_id: UUID, db: Db, admin: Admin):

    return service.retry_item(db, admin, item_id)


@router.post("/erp/retry-all")
def retry_all_outbox_items(db: Db, admin: Admin) -> dict[str, int]:

    return {"queued": service.retry_all(db, admin)}


@router.get("/audit-logs", response_model=list[AuditLogPublic])
def list_audit_logs(
    db: Db, admin: Admin, limit: Limit = 50, offset: Offset = 0
):

    rows = db.execute(
        select(AuditLog, User.email)
        .outerjoin(User, User.id == AuditLog.user_id)
        .order_by(AuditLog.created_at.desc(), AuditLog.id)
        .limit(limit)
        .offset(offset)
    )

    return [
        {
            "id": log.id,
            "actor_email": email,
            "action": log.action,
            "entity_type": log.entity_type,
            "entity_id": log.entity_id,
            "old_data": log.old_data,
            "new_data": log.new_data,
            "created_at": log.created_at
        }
        for log, email in rows
    ]
