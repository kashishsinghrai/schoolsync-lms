"""Add monotonic teacher cutoff guard columns for safe school timezone changes.

Revision ID: 0003_tz_cutoff_monotonic_guard
Revises: 0002_phase3_attendance_schema
Create Date: 2026-12-25 18:20:00.000000+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic (must fit in alembic_version.version_num VARCHAR(32)).
revision: str = "0003_tz_cutoff_monotonic_guard"
down_revision: str | Sequence[str] | None = "0002_phase3_attendance_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add teacher_cutoff_floor_date on schools and frozen teacher_edit_deadline_at on sessions."""
    op.add_column(
        "schools",
        sa.Column("teacher_cutoff_floor_date", sa.Date(), nullable=True),
    )
    op.add_column(
        "attendance_sessions",
        sa.Column("teacher_edit_deadline_at", sa.DateTime(timezone=True), nullable=True),
    )
    # Backfill existing session deadlines to (attendance_date + 2 days) 00:00 in school timezone
    # converted to UTC so pre-existing rows respect the monotonic cutoff clamp.
    op.execute(
        """
        UPDATE attendance_sessions AS s
        SET teacher_edit_deadline_at = ((s.attendance_date + 2)::timestamp AT TIME ZONE sc.timezone)
        FROM schools AS sc
        WHERE sc.id = s.school_id AND s.teacher_edit_deadline_at IS NULL;
        """
    )


def downgrade() -> None:
    """Remove monotonic teacher cutoff guard columns added in revision 0003."""
    op.drop_column("attendance_sessions", "teacher_edit_deadline_at")
    op.drop_column("schools", "teacher_cutoff_floor_date")
