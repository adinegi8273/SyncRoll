from sqlalchemy import UniqueConstraint
from sqlalchemy.orm import configure_mappers

import backend.app.models

from backend.app.database.base import Base


def test_models_registered():

    configure_mappers()

    expected_tables = {
        "users",
        "departments",
        "faculty",
        "students",
        "academic_terms",
        "sections",
        "student_enrollments",
        "subjects",
        "class_sessions",
        "attendance_records",
        "sync_operations",
        "erp_outbox",
        "audit_logs"
    }

    assert set(Base.metadata.tables) == expected_tables


def test_duplicate_attendance_constraint():

    table = Base.metadata.tables["attendance_records"]

    constraints = [
        constraint
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    ]

    assert any(
        set(constraint.columns.keys()) == {
            "session_id", "student_id"
        }
        for constraint in constraints
    )


def test_sync_operation_primary_key():

    table = Base.metadata.tables["sync_operations"]

    assert list(table.primary_key.columns.keys()) == [
        "operation_id"
    ]