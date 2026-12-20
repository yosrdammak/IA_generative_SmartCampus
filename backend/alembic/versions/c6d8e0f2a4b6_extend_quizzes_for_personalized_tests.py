"""Extend existing quizzes for standalone personalized tests.

Revision ID: c6d8e0f2a4b6
Revises: f5b7c9d1e3a5
Create Date: 2026-12-16 15:40:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c6d8e0f2a4b6"
down_revision: Union[str, None] = "f5b7c9d1e3a5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, None] = None


def upgrade() -> None:
    with op.batch_alter_table("quizzes") as batch:
        batch.alter_column(
            "application_id",
            existing_type=sa.Integer(),
            nullable=True,
        )
        batch.add_column(sa.Column("user_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("institution", sa.String(length=10), nullable=True))
        batch.add_column(sa.Column("orientation", sa.String(length=150), nullable=True))
        batch.add_column(sa.Column("profile_snapshot", sa.JSON(), nullable=True))
        batch.add_column(
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch.add_column(
            sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch.create_foreign_key("fk_quizzes_user_id_users", "users", ["user_id"], ["id"])

    op.create_index("ix_quizzes_user_id", "quizzes", ["user_id"])
    op.execute(
        "UPDATE quizzes SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL"
    )


def downgrade() -> None:
    op.drop_index("ix_quizzes_user_id", table_name="quizzes")
    with op.batch_alter_table("quizzes") as batch:
        batch.drop_constraint("fk_quizzes_user_id_users", type_="foreignkey")
        batch.drop_column("submitted_at")
        batch.drop_column("created_at")
        batch.drop_column("profile_snapshot")
        batch.drop_column("orientation")
        batch.drop_column("institution")
        batch.drop_column("user_id")
        batch.alter_column(
            "application_id",
            existing_type=sa.Integer(),
            nullable=False,
        )
