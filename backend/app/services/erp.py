"""Delivers attendance from the outbox table to the college ERP."""

import random
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from uuid import UUID

import httpx
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.exceptions import (
    InvalidOperationError,
    NotFoundError
)
from backend.app.models.enums import OutboxStatus
from backend.app.models.identity import User
from backend.app.models.synchronization import ERPOutbox
from backend.app.services.common import add_audit_log


# If a worker crashes while sending, another one may take the item
# after this time. It must be longer than sending a full batch takes.
LEASE = timedelta(minutes=5)

MAX_BACKOFF_SECONDS = 300


class ERPUnavailableError(Exception):
    """Temporary problem. Trying again later can work."""


class ERPRejectedError(Exception):
    """The ERP refused the data. Trying again gives the same answer."""


class ERPClient:
    """Adapter for the ERP. For a real college ERP, change this class."""

    def __init__(self):

        self.http = httpx.Client(
            base_url=settings.erp_base_url,
            headers={"X-API-Key": settings.erp_api_key.get_secret_value()},
            timeout=5
        )

    def send(self, payload: dict) -> None:

        key = f"{payload['attendance_id']}:{payload['version']}"

        try:
            response = self.http.post(
                "/attendance",
                json=payload,
                headers={"Idempotency-Key": key}
            )

        except httpx.TransportError as exc:
            raise ERPUnavailableError(
                f"Cannot reach the ERP ({type(exc).__name__})"
            ) from exc

        if response.is_success:
            return

        message = f"ERP answered with status {response.status_code}"

        # 401 and 403 mean our key is wrong. The data itself is fine,
        # so keep it and retry after the key is fixed.
        if (
            response.is_server_error
            or response.status_code in (401, 403, 408, 429)
        ):
            raise ERPUnavailableError(message)

        raise ERPRejectedError(message)


def backoff_seconds(retry_count: int) -> float:
    """2, 4, 8 ... up to 300 seconds, plus a little randomness.

    The randomness stops many items from retrying at the same moment.
    """

    delay = min(2 ** min(retry_count, 10), MAX_BACKOFF_SECONDS)

    return delay * random.uniform(0.8, 1.2)


def claim_items(db: Session, limit: int) -> list[tuple[UUID, dict]]:
    """Reserve items for this worker.

    SKIP LOCKED lets several workers run together without taking
    the same row.
    """

    now = datetime.now(timezone.utc)

    items = db.scalars(
        select(ERPOutbox)
        .where(
            or_(
                and_(
                    ERPOutbox.status == OutboxStatus.PENDING,
                    or_(
                        ERPOutbox.next_retry_at.is_(None),
                        ERPOutbox.next_retry_at <= now
                    )
                ),
                and_(
                    ERPOutbox.status == OutboxStatus.PROCESSING,
                    ERPOutbox.next_retry_at <= now
                )
            )
        )
        .order_by(ERPOutbox.created_at, ERPOutbox.attendance_version)
        .limit(limit)
        .with_for_update(skip_locked=True)
    ).all()

    claimed = [(item.id, item.payload) for item in items]

    for item in items:
        item.status = OutboxStatus.PROCESSING
        item.next_retry_at = now + LEASE

    db.commit()

    return claimed


def finish_item(
    db: Session, item_id: UUID, error: Exception | None
) -> None:

    item = db.scalar(
        select(ERPOutbox)
        .where(ERPOutbox.id == item_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )

    if item is None or item.status != OutboxStatus.PROCESSING:
        db.commit()
        return

    if error is None:
        item.status = OutboxStatus.DELIVERED
        item.next_retry_at = None
        item.last_error = None

    elif isinstance(error, ERPRejectedError):
        item.status = OutboxStatus.FAILED
        item.next_retry_at = None
        item.last_error = str(error)

    else:
        item.status = OutboxStatus.PENDING
        item.retry_count += 1
        item.last_error = str(error)
        item.next_retry_at = datetime.now(timezone.utc) + timedelta(
            seconds=backoff_seconds(item.retry_count)
        )

    db.commit()


def deliver_batch(
    db: Session, send: Callable[[dict], None], limit: int = 20
) -> int:
    """Send one batch. Returns how many items were taken."""

    items = claim_items(db, limit)

    for item_id, payload in items:

        # No database transaction is open while we wait for the ERP.
        try:
            send(payload)
            error = None

        except (ERPUnavailableError, ERPRejectedError) as exc:
            error = exc

        finish_item(db, item_id, error)

    return len(items)


# ---------- Admin screens ----------

def outbox_summary(db: Session) -> dict[str, int]:

    rows = db.execute(
        select(ERPOutbox.status, func.count()).group_by(ERPOutbox.status)
    )

    return {status.value: total for status, total in rows}


def list_outbox(
    db: Session, status: OutboxStatus | None, limit: int, offset: int
) -> list[ERPOutbox]:

    statement = select(ERPOutbox)

    if status is not None:
        statement = statement.where(ERPOutbox.status == status)

    return list(
        db.scalars(
            statement
            .order_by(ERPOutbox.created_at.desc(), ERPOutbox.id)
            .limit(limit)
            .offset(offset)
        )
    )


def retry_item(db: Session, actor: User, item_id: UUID) -> ERPOutbox:

    item = db.scalar(
        select(ERPOutbox)
        .where(ERPOutbox.id == item_id)
        .with_for_update()
    )

    if item is None:
        raise NotFoundError("Outbox item not found")

    if item.status not in (OutboxStatus.FAILED, OutboxStatus.PENDING):
        raise InvalidOperationError(
            f"This item is already {item.status.value}"
        )

    item.status = OutboxStatus.PENDING
    item.next_retry_at = None

    add_audit_log(
        db,
        actor,
        action="erp.retry_requested",
        entity_type="erp_outbox",
        entity_id=item.id
    )

    db.commit()

    return item


def retry_all(db: Session, actor: User) -> int:
    """Make every waiting or failed item ready to send now."""

    result = db.execute(
        update(ERPOutbox)
        .where(
            ERPOutbox.status.in_(
                [OutboxStatus.FAILED, OutboxStatus.PENDING]
            )
        )
        .values(status=OutboxStatus.PENDING, next_retry_at=None)
        .execution_options(synchronize_session=False)
    )

    add_audit_log(
        db,
        actor,
        action="erp.retry_all_requested",
        entity_type="erp_outbox",
        entity_id=None,
        new_data={"count": result.rowcount}
    )

    db.commit()

    return result.rowcount
