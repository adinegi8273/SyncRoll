from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from backend.app.core.dependencies import require_staff, require_student
from backend.app.database.session import get_db
from backend.app.models.identity import User
from backend.app.schemas.attendance import (
    SectionReport,
    StudentAttendance
)
from backend.app.services import reports as service
from backend.app.services.academic import get_visible_section
from backend.app.services.users import get_student_for_user


router = APIRouter(prefix="/api/v1", tags=["Reports"])

Db = Annotated[Session, Depends(get_db)]
Staff = Annotated[User, Depends(require_staff)]


@router.get("/students/me/attendance", response_model=StudentAttendance)
def read_my_attendance(
    db: Db,
    current_user: Annotated[User, Depends(require_student)]
):

    student = get_student_for_user(db, current_user)

    return service.build_student_reports(db, [student])[0]


@router.get("/reports/sections/{section_id}", response_model=SectionReport)
def read_section_report(section_id: UUID, db: Db, staff: Staff):

    section = get_visible_section(db, staff, section_id)

    return service.build_section_report(db, section)


@router.get("/reports/sections/{section_id}/csv")
def download_section_report(section_id: UUID, db: Db, staff: Staff):

    section = get_visible_section(db, staff, section_id)
    report = service.build_section_report(db, section)

    return Response(
        # The first character tells Excel that the file is UTF-8.
        content="\ufeff" + service.section_report_csv(report),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="attendance.csv"'
        }
    )
