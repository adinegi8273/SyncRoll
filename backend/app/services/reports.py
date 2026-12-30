import csv
import io
from collections import defaultdict
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.academic import Section, Subject
from backend.app.models.attendance import AttendanceRecord, ClassSession
from backend.app.models.enums import AttendanceStatus, SessionStatus
from backend.app.models.identity import Student
from backend.app.services.academic import list_section_students


def calculate(counts: dict[str, int]) -> dict:
    """Late counts as attended. Excused classes are left out completely."""

    attended = counts["present"] + counts["late"]
    total = attended + counts["absent"]

    percentage = round(100 * attended / total, 1) if total else None

    return {
        "percentage": percentage,
        "shortage": (
            total > 0
            and 100 * attended / total < settings.attendance_minimum_percent
        )
    }


def build_student_reports(
    db: Session,
    students: list[Student],
    section_id: UUID | None = None
) -> list[dict]:

    statement = (
        select(
            AttendanceRecord.student_id,
            Subject.id,
            Subject.subject_code,
            Subject.name,
            AttendanceRecord.status,
            func.count()
        )
        .join(ClassSession, ClassSession.id == AttendanceRecord.session_id)
        .join(Subject, Subject.id == ClassSession.subject_id)
        .where(
            AttendanceRecord.student_id.in_([item.id for item in students]),
            ClassSession.status != SessionStatus.CANCELLED
        )
        .group_by(
            AttendanceRecord.student_id,
            Subject.id,
            AttendanceRecord.status
        )
        .order_by(Subject.subject_code)
    )

    if section_id is not None:
        statement = statement.where(ClassSession.section_id == section_id)

    def empty_counts() -> dict[str, int]:
        return {status.value: 0 for status in AttendanceStatus}

    counts: dict = defaultdict(lambda: defaultdict(empty_counts))

    for student_id, subject_id, code, name, status, total in db.execute(
        statement
    ):
        counts[student_id][(subject_id, code, name)][status.value] = total

    reports = []

    for student in students:

        overall = empty_counts()
        subjects = []

        for (subject_id, code, name), numbers in counts[student.id].items():

            for status, total in numbers.items():
                overall[status] += total

            subjects.append({
                "subject_id": subject_id,
                "subject_code": code,
                "subject_name": name,
                **numbers,
                **calculate(numbers)
            })

        reports.append({
            "student_id": student.id,
            "roll_number": student.roll_number,
            "full_name": student.full_name,
            "subjects": subjects,
            "percentage": calculate(overall)["percentage"],
            "minimum_percent": settings.attendance_minimum_percent,
            # A shortage in any one subject needs attention.
            "shortage": any(item["shortage"] for item in subjects)
        })

    return reports


def build_section_report(db: Session, section: Section) -> dict:

    students = list_section_students(db, section.id)

    return {
        "section_id": section.id,
        "section_name": section.name,
        "minimum_percent": settings.attendance_minimum_percent,
        "students": build_student_reports(db, students, section.id)
    }


def safe_cell(value: str) -> str:
    """Stop Excel from running a name like '=HYPERLINK(...)' as a formula."""

    if value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value

    return value


def section_report_csv(report: dict) -> str:

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "roll_number", "full_name", "subject_code", "subject_name",
        "present", "late", "absent", "excused", "percentage", "shortage"
    ])

    for student in report["students"]:
        for subject in student["subjects"]:

            writer.writerow([
                safe_cell(student["roll_number"]),
                safe_cell(student["full_name"]),
                safe_cell(subject["subject_code"]),
                safe_cell(subject["subject_name"]),
                subject["present"],
                subject["late"],
                subject["absent"],
                subject["excused"],
                "" if subject["percentage"] is None
                else subject["percentage"],
                "yes" if subject["shortage"] else "no"
            ])

    return output.getvalue()
