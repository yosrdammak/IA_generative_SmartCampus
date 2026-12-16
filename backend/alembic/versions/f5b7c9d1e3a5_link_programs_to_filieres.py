"""Link published programs to admin-managed filieres.

Revision ID: f5b7c9d1e3a5
Revises: d4f6a8b0c2e1
Create Date: 2026-12-15 15:00:00.000000
"""

from typing import Sequence, Union

from alembic import op, context
import sqlalchemy as sa

revision: str = "f5b7c9d1e3a5"
down_revision: Union[str, None] = "d4f6a8b0c2e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _columns(table: str) -> set:
    if context.is_offline_mode():
        return set()
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    if "filiere_id" not in _columns("programs"):
        op.add_column("programs", sa.Column("filiere_id", sa.Integer(), nullable=True))
        op.create_foreign_key(
            "fk_programs_filiere_id_filieres",
            "programs",
            "filieres",
            ["filiere_id"],
            ["id"],
            ondelete="SET NULL",
        )
        op.create_unique_constraint(
            "uq_programs_filiere_id", "programs", ["filiere_id"]
        )
        op.create_index("ix_programs_filiere_id", "programs", ["filiere_id"])


def downgrade() -> None:
    if "filiere_id" in _columns("programs"):
        op.drop_index("ix_programs_filiere_id", table_name="programs")
        op.drop_constraint("uq_programs_filiere_id", "programs", type_="unique")
        op.drop_constraint(
            "fk_programs_filiere_id_filieres", "programs", type_="foreignkey"
        )
        op.drop_column("programs", "filiere_id")
