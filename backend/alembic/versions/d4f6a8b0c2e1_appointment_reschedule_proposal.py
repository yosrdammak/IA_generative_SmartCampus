"""Appointment reschedule proposal made by staff.

Revision ID: d4f6a8b0c2e1
Revises: c8e4f7a1b2d3
Create Date: 2026-12-15 12:00:00.000000
"""

from typing import Sequence, Union

from alembic import op, context
import sqlalchemy as sa

revision: str = "d4f6a8b0c2e1"
down_revision: Union[str, None] = "c8e4f7a1b2d3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(table: str) -> set:
    if context.is_offline_mode():
        return set()
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    columns = _columns("appointments")
    if "proposed_at" not in columns:
        op.add_column(
            "appointments",
            sa.Column("proposed_at", sa.DateTime(timezone=True), nullable=True),
        )
    if "reschedule_note" not in columns:
        op.add_column(
            "appointments",
            sa.Column("reschedule_note", sa.Text(), nullable=True),
        )


def downgrade() -> None:
    columns = _columns("appointments")
    if "reschedule_note" in columns:
        op.drop_column("appointments", "reschedule_note")
    if "proposed_at" in columns:
        op.drop_column("appointments", "proposed_at")
