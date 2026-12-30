from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean, DateTime, ForeignKey, String, func, true
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import Base, UUIDPrimaryKeyMixin
from backend.app.models.enums import UserRole, database_enum


class User(UUIDPrimaryKeyMixin, Base):

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False
    )

    password_hash: Mapped[str] = mapped_column(
        String(255), nullable=False
    )

    role: Mapped[UserRole] = mapped_column(
        database_enum(UserRole, "user_role"),
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=true(), nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )


class Department(UUIDPrimaryKeyMixin, Base):

    __tablename__ = "departments"

    name: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    code: Mapped[str] = mapped_column(
        String(20), unique=True, nullable=False
    )


class Faculty(UUIDPrimaryKeyMixin, Base):

    __tablename__ = "faculty"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id"),
        unique=True,
        nullable=False
    )

    department_id: Mapped[UUID] = mapped_column(
        ForeignKey("departments.id"), nullable=False
    )

    employee_code: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False
    )

    full_name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )


class Student(UUIDPrimaryKeyMixin, Base):

    __tablename__ = "students"

    user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id"),
        unique=True,
        nullable=True
    )

    department_id: Mapped[UUID] = mapped_column(
        ForeignKey("departments.id"), nullable=False
    )

    roll_number: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False
    )

    full_name: Mapped[str] = mapped_column(
        String(150), nullable=False
    )