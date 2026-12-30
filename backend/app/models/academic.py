from __future__ import annotations

from datetime import date, datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.base import Base, UUIDPrimaryKeyMixin


class AcademicTerm(UUIDPrimaryKeyMixin, Base):

    __tablename__ = "academic_terms"

    __table_args__ = (
        CheckConstraint(
            "end_date >= start_date",
            name="valid_dates"
        ),
    )

    name: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False
    )

    start_date: Mapped[date] = mapped_column(
        Date, nullable=False
    )

    end_date: Mapped[date] = mapped_column(
        Date, nullable=False
    )


class Section(UUIDPrimaryKeyMixin, Base):

    __tablename__ = "sections"

    __table_args__ = (
        UniqueConstraint(
            "department_id", "term_id", "name",
            name="uq_sections_department_term_name"
        ),
    )

    department_id: Mapped[UUID] = mapped_column(
        ForeignKey("departments.id"), nullable=False
    )

    term_id: Mapped[UUID] = mapped_column(
        ForeignKey("academic_terms.id"), nullable=False
    )

    name: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    enrollments: Mapped[list[StudentEnrollment]] = relationship(
        back_populates="section"
    )


class StudentEnrollment(UUIDPrimaryKeyMixin, Base):

    __tablename__ = "student_enrollments"

    __table_args__ = (
        UniqueConstraint(
            "student_id", "section_id",
            name="uq_enrollments_student_section"
        ),
    )

    student_id: Mapped[UUID] = mapped_column(
        ForeignKey("students.id"), nullable=False
    )

    section_id: Mapped[UUID] = mapped_column(
        ForeignKey("sections.id"), nullable=False
    )

    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    section: Mapped[Section] = relationship(
        back_populates="enrollments"
    )


class Subject(UUIDPrimaryKeyMixin, Base):

    __tablename__ = "subjects"

    department_id: Mapped[UUID] = mapped_column(
        ForeignKey("departments.id"), nullable=False
    )

    subject_code: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False
    )

    name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )