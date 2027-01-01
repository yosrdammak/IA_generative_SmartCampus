"""profile study-level details: degree (licence/master) and prepa concours

Revision ID: b8c4d2e6f701
Revises: d7e9f1a3b5c7
Create Date: 2027-01-01

"""

from typing import Sequence, Union

from alembic import op, context
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b8c4d2e6f701"
down_revision: Union[str, None] = "d7e9f1a3b5c7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = (
    ("degree_name", sa.String(length=160)),
    ("institution", sa.String(length=160)),
    ("degree_year", sa.Integer()),
    ("degree_average", sa.Float()),
    ("core_subject_grades", sa.JSON()),
    ("prepa_track", sa.String(length=80)),
    ("concours_year", sa.Integer()),
    ("concours_average", sa.Float()),
    ("concours_rank", sa.Integer()),
)


def upgrade() -> None:
    if context.is_offline_mode():
        for name, type_ in COLUMNS:
            op.add_column("profiles", sa.Column(name, type_, nullable=True))
        return
    columns = {c["name"] for c in sa.inspect(op.get_bind()).get_columns("profiles")}
    for name, type_ in COLUMNS:
        if name not in columns:
            op.add_column("profiles", sa.Column(name, type_, nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("profiles") as batch:
        for name, _ in reversed(COLUMNS):
            batch.drop_column(name)
