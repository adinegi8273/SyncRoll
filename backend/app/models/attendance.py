from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import (CheckConstraint,DateTime,ForeignKey,Index, Integer, UniqueConstraint,func,text)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.base import Base, UUIDPrimaryKeyMixin
from backend.app.models.enums import (AttendanceStatus, SessionStatus, database_enum)


class ClassSession(UUIDPrimaryKeyMixin, Base):

    __tablename__ = "class_sessions"

    __table_args__ = (
        UniqueConstraint(
            "section_id", "subject_id", "starts_at",
            name="uq_class_session"
        ),
        CheckConstraint(
            "ends_at IS NULL OR ends_at > starts_at",
            name="valid_session_time"
        ),
        Index(
            "ix_class_sessions_faculty_start",
            "faculty_id", "starts_at"
        ),
    )

    faculty_id: Mapped[UUID] = mapped_column(
        ForeignKey("faculty.id"), nullable=False
    )

    subject_id: Mapped[UUID] = mapped_column(
        ForeignKey("subjects.id"), nullable=False
    )

    section_id: Mapped[UUID] = mapped_column(
        ForeignKey("sections.id"), nullable=False
    )

    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    ends_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    status: Mapped[SessionStatus] = mapped_column(
        database_enum(SessionStatus, "session_status"),
        server_default=text("'scheduled'"),
        nullable=False
    )

    attendance_records: Mapped[list[AttendanceRecord]] = relationship(
        back_populates="session"
    )


class AttendanceRecord(UUIDPrimaryKeyMixin, Base):

    __tablename__ = "attendance_records"

    __table_args__ = (
        UniqueConstraint(
            "session_id", "student_id",
            name="uq_attendance_session_student"
        ),
        CheckConstraint(
            "version >= 1",
            name="positive_version"
        ),
    )

    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("class_sessions.id"), nullable=False
    )

    student_id: Mapped[UUID] = mapped_column(
        ForeignKey("students.id"), nullable=False
    )

    recorded_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.id"), nullable=False
    )

    status: Mapped[AttendanceStatus] = mapped_column(
        database_enum(AttendanceStatus, "attendance_status"),
        nullable=False
    )

    version: Mapped[int] = mapped_column(
        Integer, server_default=text("1"), nullable=False
    )

    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    session: Mapped[ClassSession] = relationship(
        back_populates="attendance_records"
    )