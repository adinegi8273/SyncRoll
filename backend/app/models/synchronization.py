from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (CheckConstraint,DateTime, ForeignKey,Index, Integer, String,Text,UniqueConstraint, Uuid, func, text)

from sqlalchemy.dialects.postgresql import JSONB

from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import Base, UUIDPrimaryKeyMixin
from backend.app.models.enums import ( OutboxStatus, SyncStatus, database_enum)


class SyncOperation(Base):

    __tablename__ = "sync_operations"

    operation_id: Mapped[UUID] = mapped_column(
        Uuid, primary_key=True
    )

    actor_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id"), nullable=False
    )

    payload_hash: Mapped[str] = mapped_column(
        String(64), nullable=False
    )

    status: Mapped[SyncStatus] = mapped_column(
        database_enum(SyncStatus, "sync_status"),
        nullable=False
    )

    response_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB
    )

    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )


class ERPOutbox(UUIDPrimaryKeyMixin, Base):

    __tablename__ = "erp_outbox"

    __table_args__ = (
        UniqueConstraint(
            "attendance_id", "attendance_version",
            name="uq_erp_attendance_version"
        ),
        CheckConstraint(
            "retry_count >= 0",
            name="nonnegative_retries"
        ),
        CheckConstraint(
            "attendance_version >= 1",
            name="positive_attendance_version"
        ),
        Index(
            "ix_erp_outbox_status_retry",
            "status", "next_retry_at"
        ),
    )

    attendance_id: Mapped[UUID] = mapped_column(
        ForeignKey("attendance_records.id"),
        nullable=False
    )

    attendance_version: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False
    )

    status: Mapped[OutboxStatus] = mapped_column(
        database_enum(OutboxStatus, "outbox_status"),
        server_default=text("'pending'"),
        nullable=False
    )

    retry_count: Mapped[int] = mapped_column(
        Integer, server_default=text("0"), nullable=False
    )

    next_retry_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    last_error: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )


class AuditLog(UUIDPrimaryKeyMixin, Base):

    __tablename__ = "audit_logs"

    user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )

    action: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    entity_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    entity_id: Mapped[UUID | None] = mapped_column(Uuid)

    old_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB
    )

    new_data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )