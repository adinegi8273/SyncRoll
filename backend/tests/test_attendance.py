from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from backend.app.models.academic import (
    AcademicTerm,
    Section,
    StudentEnrollment,
    Subject
)
from backend.app.models.attendance import AttendanceRecord, ClassSession
from backend.app.models.enums import OutboxStatus, UserRole
from backend.app.models.identity import Department, Faculty, Student
from backend.app.models.synchronization import ERPOutbox
from backend.app.services.erp import (
    ERPRejectedError,
    ERPUnavailableError,
    deliver_batch
)


def code(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex[:8]}".upper()


@pytest.fixture
def school(db, make_user):
    """One teacher, one section, two enrolled students, one class."""

    teacher_user = make_user(UserRole.FACULTY)
    student_user = make_user(UserRole.STUDENT)
    now = datetime.now(timezone.utc)

    department = Department(name="CSE", code=code("CSE"))
    term = AcademicTerm(
        name=code("TERM"),
        start_date=now.date(),
        end_date=now.date() + timedelta(days=90)
    )
    db.add_all([department, term])
    db.flush()

    teacher = Faculty(
        user_id=teacher_user.id,
        department_id=department.id,
        employee_code=code("E"),
        full_name="Test Teacher"
    )
    subject = Subject(
        department_id=department.id, subject_code=code("S"), name="DBMS"
    )
    section = Section(
        department_id=department.id, term_id=term.id, name="A"
    )
    students = [
        Student(
            department_id=department.id,
            roll_number=code("R"),
            full_name=f"Student {number}",
            user_id=student_user.id if number == 1 else None
        )
        for number in (1, 2)
    ]
    db.add_all([teacher, subject, section, *students])
    db.flush()

    db.add_all([
        StudentEnrollment(student_id=student.id, section_id=section.id)
        for student in students
    ])
    session = ClassSession(
        faculty_id=teacher.id,
        subject_id=subject.id,
        section_id=section.id,
        starts_at=now
    )
    db.add(session)
    db.commit()

    return SimpleNamespace(
        teacher_user=teacher_user,
        student_user=student_user,
        department=department,
        subject=subject,
        section=section,
        students=students,
        session=session
    )


@pytest.fixture
def operation(school):

    def create(status="present", base_version=0, **changes):

        return {
            "operation_id": str(uuid4()),
            "session_id": str(school.session.id),
            "student_id": str(school.students[0].id),
            "status": status,
            "base_version": base_version,
            "recorded_at": datetime.now(timezone.utc).isoformat()
        } | changes

    return create


@pytest.fixture
def send(client, auth, school):

    def call(*operations, user=None):

        response = client.post(
            "/api/v1/sync/attendance",
            headers=auth(user or school.teacher_user),
            json={"operations": list(operations)}
        )

        assert response.status_code == 200, response.text

        return response.json()["results"]

    return call


def count_rows(db, model, *where) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*where))


# ---------- Synchronization ----------

def test_new_attendance_creates_one_outbox_item(db, send, operation, school):

    [result] = send(operation())

    assert result["result"] == "accepted"
    assert result["server_version"] == 1

    record = db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.session_id == school.session.id
        )
    )
    item = db.scalar(
        select(ERPOutbox).where(ERPOutbox.attendance_id == record.id)
    )

    assert item.payload["roll_number"] == school.students[0].roll_number
    assert item.payload["status"] == "present"


def test_same_operation_twice_changes_nothing(db, send, operation, school):

    request = operation()

    first = send(request)
    second = send(request)

    assert first == second

    assert count_rows(
        db,
        AttendanceRecord,
        AttendanceRecord.session_id == school.session.id
    ) == 1


def test_late_replay_does_not_undo_newer_change(send, operation):

    old = operation("absent")

    send(old)
    send(operation("present", base_version=1))

    [replayed] = send(old)
    assert replayed["server_version"] == 1

    # The record itself is still at version 2.
    [check] = send(operation("late", base_version=2))
    assert check["result"] == "accepted"
    assert check["server_version"] == 3


def test_operation_id_cannot_be_reused(send, operation, admin):

    request = operation("present")
    send(request)

    [changed] = send(request | {"status": "absent"})
    assert changed["result"] == "rejected"

    [other_person] = send(request, user=admin)
    assert other_person["result"] == "rejected"


def test_stale_version_is_a_conflict(send, operation, admin):

    send(operation("present"))
    send(operation("absent", base_version=1), user=admin)

    # The teacher's device still thinks version 1 is the newest.
    [conflict] = send(operation("late", base_version=1))

    assert conflict["result"] == "conflict"
    assert conflict["server_status"] == "absent"
    assert conflict["server_version"] == 2

    # The teacher decides to keep their own answer.
    [resolved] = send(operation("late", base_version=2))

    assert resolved["result"] == "accepted"
    assert resolved["server_version"] == 3


def test_two_devices_with_same_answer_do_not_conflict(send, operation):

    send(operation("present"))
    [second] = send(operation("present", base_version=0))

    assert second["result"] == "accepted"
    assert second["server_version"] == 1


def test_one_bad_operation_does_not_block_others(send, operation, school):

    results = send(
        operation(student_id=str(uuid4())),
        operation(student_id=str(school.students[1].id))
    )

    assert [item["result"] for item in results] == ["rejected", "accepted"]


def test_teacher_cannot_mark_another_teachers_class(
    send, operation, make_user
):

    [result] = send(operation(), user=make_user(UserRole.FACULTY))

    assert result["result"] == "rejected"
    assert result["message"] == "Class not found"


def test_closed_class(client, admin, auth, send, operation, school):

    response = client.patch(
        f"/api/v1/class-sessions/{school.session.id}/status",
        headers=auth(admin),
        json={"status": "closed"}
    )
    assert response.status_code == 200

    assert send(operation())[0]["result"] == "rejected"
    assert send(operation(), user=admin)[0]["result"] == "accepted"


def test_time_without_timezone_is_refused(client, auth, operation, school):

    response = client.post(
        "/api/v1/sync/attendance",
        headers=auth(school.teacher_user),
        json={"operations": [operation(recorded_at="2026-01-01T10:00:00")]}
    )

    assert response.status_code == 422


def test_future_device_clock_is_corrected(db, send, operation, school):

    future = datetime.now(timezone.utc) + timedelta(days=400)
    send(operation(recorded_at=future.isoformat()))

    record = db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.session_id == school.session.id
        )
    )

    assert record.recorded_at <= datetime.now(timezone.utc)


def test_offline_bundle(client, auth, send, operation, school):

    send(operation("late"))

    response = client.get(
        "/api/v1/sync/bundle", headers=auth(school.teacher_user)
    )

    [session] = response.json()["sessions"]
    marks = {
        item["student_id"]: (item["status"], item["version"])
        for item in session["roster"]
    }

    assert marks == {
        str(school.students[0].id): ("late", 1),
        str(school.students[1].id): (None, 0)
    }


# ---------- ERP delivery ----------

def our_item(db, school) -> ERPOutbox:

    return db.scalar(
        select(ERPOutbox)
        .join(
            AttendanceRecord,
            AttendanceRecord.id == ERPOutbox.attendance_id
        )
        .where(AttendanceRecord.session_id == school.session.id)
        .execution_options(populate_existing=True)
    )


def test_erp_outage_keeps_the_item_for_retry(db, send, operation, school):

    send(operation())

    def broken_erp(payload):
        raise ERPUnavailableError("ERP is down")

    deliver_batch(db, broken_erp, limit=10_000)

    item = our_item(db, school)
    assert item.status == OutboxStatus.PENDING
    assert item.retry_count == 1
    assert item.next_retry_at > datetime.now(timezone.utc)

    # It is not sent again before its retry time.
    sent = []
    deliver_batch(db, sent.append, limit=10_000)
    assert item.payload not in sent

    item.next_retry_at = datetime.now(timezone.utc)
    db.commit()

    deliver_batch(db, sent.append, limit=10_000)
    assert item.payload in sent
    assert our_item(db, school).status == OutboxStatus.DELIVERED


def test_erp_refusal_waits_for_admin(
    client, admin, auth, db, send, operation, school
):

    send(operation())

    def refuse(payload):
        raise ERPRejectedError("Unknown roll number")

    deliver_batch(db, refuse, limit=10_000)

    item = our_item(db, school)
    assert item.status == OutboxStatus.FAILED

    response = client.post(
        f"/api/v1/erp/outbox/{item.id}/retry", headers=auth(admin)
    )

    assert response.json()["status"] == "pending"


# ---------- Reports ----------

def test_percentage_and_shortage(
    client, auth, db, send, operation, school
):

    marks = ["present", "late", "absent", "absent", "excused"]

    for number, status in enumerate(marks):

        session = ClassSession(
            faculty_id=school.session.faculty_id,
            subject_id=school.subject.id,
            section_id=school.section.id,
            starts_at=school.session.starts_at + timedelta(hours=number + 1)
        )
        db.add(session)
        db.commit()

        send(operation(status, session_id=str(session.id)))

    response = client.get(
        "/api/v1/students/me/attendance", headers=auth(school.student_user)
    )

    # 2 attended out of 4. The excused class is not counted.
    assert response.json()["percentage"] == 50.0
    assert response.json()["shortage"] is True

    report = client.get(
        f"/api/v1/reports/sections/{school.section.id}",
        headers=auth(school.teacher_user)
    ).json()

    percentages = {
        item["student_id"]: item["percentage"] for item in report["students"]
    }

    assert percentages == {
        str(school.students[0].id): 50.0,
        str(school.students[1].id): None
    }


def test_csv_report_blocks_excel_formulas(
    client, auth, db, send, operation, school
):

    school.students[0].full_name = "=1+1"
    db.commit()
    send(operation())

    response = client.get(
        f"/api/v1/reports/sections/{school.section.id}/csv",
        headers=auth(school.teacher_user)
    )

    assert response.status_code == 200
    assert "'=1+1" in response.text


def test_teacher_only_sees_own_students(client, auth, make_user, school):

    stranger = auth(make_user(UserRole.FACULTY))
    teacher = auth(school.teacher_user)

    paths = [
        f"/api/v1/reports/sections/{school.section.id}",
        f"/api/v1/reports/sections/{school.section.id}/csv",
        f"/api/v1/sections/{school.section.id}/students"
    ]

    for path in paths:
        assert client.get(path, headers=stranger).status_code == 404
        assert client.get(path, headers=teacher).status_code == 200

    url = f"/api/v1/students?department_id={school.department.id}"

    assert client.get(url, headers=stranger).json() == []
    assert len(client.get(url, headers=teacher).json()) == 2


# ---------- Academic setup ----------

def test_academic_setup_and_enrollment(client, admin, auth, school):

    headers = auth(admin)
    department_id = str(school.department.id)

    term = client.post(
        "/api/v1/terms",
        headers=headers,
        json={
            "name": code("T"),
            "start_date": "2027-01-01",
            "end_date": "2027-05-31"
        }
    )
    assert term.status_code == 201

    subject = {
        "department_id": department_id,
        "subject_code": code("X"),
        "name": "Networks"
    }
    url = "/api/v1/subjects"
    assert client.post(url, headers=headers, json=subject).status_code == 201
    assert client.post(url, headers=headers, json=subject).status_code == 409

    section = client.post(
        "/api/v1/sections",
        headers=headers,
        json={
            "department_id": department_id,
            "term_id": term.json()["id"],
            "name": "b"
        }
    ).json()

    students_url = f"/api/v1/sections/{section['id']}/students"
    student_id = str(school.students[0].id)
    body = {"student_ids": [student_id]}

    first = client.post(students_url, headers=headers, json=body)
    again = client.post(students_url, headers=headers, json=body)
    assert first.json() == {"enrolled": 1, "already_enrolled": 0}
    assert again.json() == {"enrolled": 0, "already_enrolled": 1}

    removed = client.delete(f"{students_url}/{student_id}", headers=headers)
    assert removed.status_code == 204


def test_schedule_class(client, admin, auth, school):

    body = {
        "subject_id": str(school.subject.id),
        "section_id": str(school.section.id),
        "starts_at": "2027-01-10T10:00:00+05:30"
    }
    url = "/api/v1/class-sessions"

    # A teacher's own class. The teacher is filled in automatically.
    created = client.post(url, headers=auth(school.teacher_user), json=body)
    assert created.status_code == 201
    assert created.json()["faculty_name"] == "Test Teacher"

    again = client.post(url, headers=auth(school.teacher_user), json=body)
    assert again.status_code == 409

    # An admin must say who teaches it.
    assert client.post(url, headers=auth(admin), json=body).status_code == 400


def import_csv(client, headers, text, section_id):

    return client.post(
        f"/api/v1/students/import?section_id={section_id}",
        headers=headers,
        files={"file": ("students.csv", text.encode("utf-8-sig"))}
    )


def test_roster_import(client, admin, auth, school):

    header = "roll_number,full_name,department_code\n"
    department = school.department.code
    rolls = [code("N"), code("N")]

    good = header + "".join(
        f"{roll},New Student,{department}\n" for roll in rolls
    )

    response = import_csv(client, auth(admin), good, school.section.id)
    assert response.json() == {"created": 2, "existing": 0, "enrolled": 2}

    response = import_csv(client, auth(admin), good, school.section.id)
    assert response.json() == {"created": 0, "existing": 2, "enrolled": 0}

    # One bad line means that nothing is saved.
    new_roll = code("N")
    bad = header + f"{new_roll},Fine,{department}\nX,Bad,NO-SUCH\n"

    response = import_csv(client, auth(admin), bad, school.section.id)
    assert response.status_code == 400
    assert "line 3" in response.json()["detail"]

    students = client.get(
        f"/api/v1/students?department_id={school.department.id}",
        headers=auth(admin)
    ).json()
    assert new_roll not in {item["roll_number"] for item in students}


@pytest.mark.parametrize("path", [
    "/api/v1/erp/summary",
    "/api/v1/erp/outbox",
    "/api/v1/audit-logs"
])
def test_admin_screens_are_admin_only(client, admin, auth, school, path):

    assert client.get(path).status_code == 401
    assert client.get(
        path, headers=auth(school.teacher_user)
    ).status_code == 403
    assert client.get(path, headers=auth(admin)).status_code == 200
