from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    model_validator
)

from backend.app.models.enums import (
    AttendanceStatus,
    SessionStatus,
    SyncStatus
)


# ---------- Class sessions ----------

class ClassSessionCreate(BaseModel):

    # Admins choose the teacher. Faculty can leave this empty,
    # because they can only schedule their own classes.
    faculty_id: UUID | None = None
    subject_id: UUID
    section_id: UUID
    starts_at: AwareDatetime
    ends_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def check_times(self):

        if self.ends_at is not None and self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be after starts_at")

        return self


class ClassSessionStatusUpdate(BaseModel):

    status: SessionStatus


class ClassSessionPublic(BaseModel):

    id: UUID
    faculty_id: UUID
    faculty_name: str
    subject_id: UUID
    subject_code: str
    subject_name: str
    section_id: UUID
    section_name: str
    starts_at: datetime
    ends_at: datetime | None
    status: SessionStatus


# ---------- Offline bundle ----------

class RosterEntry(BaseModel):

    student_id: UUID
    roll_number: str
    full_name: str
    status: AttendanceStatus | None
    version: int


class BundleSession(ClassSessionPublic):

    roster: list[RosterEntry]


class OfflineBundle(BaseModel):

    generated_at: datetime
    sessions: list[BundleSession]


# ---------- Synchronization ----------

class AttendanceOperation(BaseModel):

    operation_id: UUID
    session_id: UUID
    student_id: UUID
    status: AttendanceStatus

    # The version this device saw before the change. 0 = not marked yet.
    base_version: Annotated[int, Field(ge=0, le=2_000_000_000)]

    recorded_at: AwareDatetime


class SyncRequest(BaseModel):

    operations: Annotated[
        list[AttendanceOperation],
        Field(min_length=1, max_length=200)
    ]


class OperationResult(BaseModel):

    operation_id: UUID
    result: SyncStatus
    message: str | None = None

    # What the server has now, so the device can update itself.
    server_status: AttendanceStatus | None = None
    server_version: int = 0


class SyncResponse(BaseModel):

    results: list[OperationResult]


# ---------- Reports ----------

class SubjectAttendance(BaseModel):

    subject_id: UUID
    subject_code: str
    subject_name: str
    present: int
    late: int
    absent: int
    excused: int
    percentage: float | None
    shortage: bool


class StudentAttendance(BaseModel):

    student_id: UUID
    roll_number: str
    full_name: str
    percentage: float | None
    minimum_percent: float
    shortage: bool
    subjects: list[SubjectAttendance]


class SectionReport(BaseModel):

    section_id: UUID
    section_name: str
    minimum_percent: float
    students: list[StudentAttendance]


# ---------- ERP outbox and audit ----------

class OutboxItem(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    attendance_id: UUID
    attendance_version: int
    payload: dict
    status: Literal["pending", "processing", "delivered", "failed"]
    retry_count: int
    next_retry_at: datetime | None
    last_error: str | None
    created_at: datetime


class OutboxSummary(BaseModel):

    pending: int = 0
    processing: int = 0
    delivered: int = 0
    failed: int = 0


class AuditLogPublic(BaseModel):

    id: UUID
    actor_email: str | None
    action: str
    entity_type: str
    entity_id: UUID | None
    old_data: dict | None
    new_data: dict | None
    created_at: datetime
