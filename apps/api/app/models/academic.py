"""Academic structure, date-bounded enrolment, and teacher assignment ORM models."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import EnrolmentStatus, TeacherAssignmentRole, pg_enum
from app.models.mixins import CreatedAtMixin, UpdatedAtMixin, UUIDPrimaryKeyMixin


class AcademicYear(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Per-school academic year keeping promotions isolated from historical attendance."""

    __tablename__ = "academic_years"
    __table_args__ = (
        # Composite (school_id, id) lets child tables enforce same-school FKs in PostgreSQL.
        UniqueConstraint("school_id", "id", name="uq_academic_years_school_id"),
        UniqueConstraint("school_id", "name", name="uq_academic_years_school_name"),
        CheckConstraint("end_date > start_date", name="ck_academic_years_dates"),
        # Only one academic year can be active default per school at any time.
        Index(
            "uq_academic_years_one_current",
            "school_id",
            unique=True,
            postgresql_where=text("is_current = true"),
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("schools.id", name="fk_academic_years_school_id", ondelete="RESTRICT"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(32), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_current: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )


class SchoolClass(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Class definition (grades 1-12) scoped strictly to a single school tenant."""

    __tablename__ = "classes"
    __table_args__ = (
        UniqueConstraint("school_id", "id", name="uq_classes_school_id"),
        UniqueConstraint("school_id", "name", name="uq_classes_school_name"),
        CheckConstraint("grade_level BETWEEN 1 AND 12", name="ck_classes_grade_level"),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("schools.id", name="fk_classes_school_id", ondelete="RESTRICT"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    grade_level: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )


class Section(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Named classroom section scoped to one academic year and class inside a school."""

    __tablename__ = "sections"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "academic_year_id"],
            ["academic_years.school_id", "academic_years.id"],
            name="fk_sections_school_year",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "class_id"],
            ["classes.school_id", "classes.id"],
            name="fk_sections_school_class",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("school_id", "id", name="uq_sections_school_id"),
        # Exposes (school_id, academic_year_id, id) so enrolments and sessions must match
        # the section's exact academic_year_id at the database storage layer.
        UniqueConstraint("school_id", "academic_year_id", "id", name="uq_sections_school_year_id"),
        UniqueConstraint(
            "school_id",
            "academic_year_id",
            "class_id",
            "name",
            name="uq_sections_unique_name",
        ),
        CheckConstraint("capacity IS NULL OR capacity > 0", name="ck_sections_capacity"),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    class_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(32), nullable=False)
    room_label: Mapped[str | None] = mapped_column(String(32), nullable=True)
    capacity: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )


class StudentEnrolment(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Date-bounded student membership in a section with DB-enforced non-overlap."""

    __tablename__ = "student_enrolments"
    __table_args__ = (
        # Composite FK prevents cross-school or wrong-academic-year section enrolments.
        ForeignKeyConstraint(
            ["school_id", "academic_year_id", "section_id"],
            ["sections.school_id", "sections.academic_year_id", "sections.id"],
            name="fk_enrolments_school_year_section",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["users.school_id", "users.id"],
            name="fk_enrolments_school_student",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "enrolled_by_id"],
            ["users.school_id", "users.id"],
            name="fk_enrolments_school_actor",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "(status = 'ACTIVE' AND end_date IS NULL) OR "
            "(status <> 'ACTIVE' AND end_date IS NOT NULL AND end_date >= start_date)",
            name="ck_student_enrolments_dates",
        ),
        CheckConstraint("roll_number IS NULL OR roll_number > 0", name="ck_enrolments_roll"),
        Index(
            "uq_student_enrolments_one_active_per_year",
            "school_id",
            "academic_year_id",
            "student_id",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
        ),
        Index(
            "uq_student_enrolments_active_roll",
            "school_id",
            "section_id",
            "roll_number",
            unique=True,
            postgresql_where=text("status = 'ACTIVE' AND roll_number IS NOT NULL"),
        ),
        # Uses PostgreSQL btree_gist + daterange so no two enrolments for the same student and
        # academic year can overlap any calendar date, including active rows with NULL end_date.
        ExcludeConstraint(
            ("school_id", "="),
            ("academic_year_id", "="),
            ("student_id", "="),
            (text("daterange(start_date, end_date, '[]')"), "&&"),
            name="ex_student_enrolments_no_overlap",
            using="gist",
        ),
        Index(
            "ix_student_enrolments_section_dates",
            "school_id",
            "section_id",
            "start_date",
            "end_date",
        ),
        Index(
            "ix_student_enrolments_student_year",
            "school_id",
            "academic_year_id",
            "student_id",
            "start_date",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    section_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    student_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    roll_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[EnrolmentStatus] = mapped_column(
        pg_enum(EnrolmentStatus, "enrolment_status"),
        nullable=False,
        default=EnrolmentStatus.ACTIVE,
        server_default=text("'ACTIVE'"),
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    enrolled_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TeacherSectionAssignment(UUIDPrimaryKeyMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """Authorization link granting a teacher roster and attendance access to a section."""

    __tablename__ = "teacher_section_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "section_id"],
            ["sections.school_id", "sections.id"],
            name="fk_teacher_assign_school_section",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "teacher_id"],
            ["users.school_id", "users.id"],
            name="fk_teacher_assign_school_teacher",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["school_id", "assigned_by_id"],
            ["users.school_id", "users.id"],
            name="fk_teacher_assign_school_actor",
            ondelete="RESTRICT",
        ),
        Index(
            "uq_teacher_section_active",
            "school_id",
            "section_id",
            "teacher_id",
            unique=True,
            postgresql_where=text("is_active = true"),
        ),
        Index(
            "ix_teacher_assignments_teacher_active",
            "school_id",
            "teacher_id",
            "is_active",
        ),
    )

    school_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    section_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    teacher_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    assignment_role: Mapped[TeacherAssignmentRole] = mapped_column(
        pg_enum(TeacherAssignmentRole, "teacher_assignment_role"),
        nullable=False,
        default=TeacherAssignmentRole.CLASS_TEACHER,
        server_default=text("'CLASS_TEACHER'"),
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    assigned_by_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    unassigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
