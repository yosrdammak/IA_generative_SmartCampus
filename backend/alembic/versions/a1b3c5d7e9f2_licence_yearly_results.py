"""licence: average and rank for each of the three years

Revision ID: a1b3c5d7e9f2
Revises: f2a3b4c5d6e7
Create Date: 2027-01-02

"""

from typing import Sequence, Union

from alembic import op, context
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a1b3c5d7e9f2"
down_revision: Union[str, None] = "f2a3b4c5d6e7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = tuple(
    column for year in (1, 2, 3)
    for column in ((f"degree_average_{year}", sa.Float()), (f"degree_rank_{year}", sa.Integer()))
)


def upgrade() -> None:
    existing = set()
    if not context.is_offline_mode():
        existing = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("profiles")}
    for name, type_ in COLUMNS:
        if name not in existing:
            op.add_column("profiles", sa.Column(name, type_, nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("profiles") as batch:
        for name, _ in reversed(COLUMNS):
            batch.drop_column(name)
