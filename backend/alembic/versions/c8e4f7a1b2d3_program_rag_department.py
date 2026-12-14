"""Link published programs to departments in the RAG index."""

from alembic import op
import sqlalchemy as sa

revision = "c8e4f7a1b2d3"
down_revision = "b7d3e5f1a2c4"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("programs", sa.Column("rag_dept", sa.String(32), nullable=True))
    programs = sa.table(
        "programs", sa.column("institution"), sa.column("name"), sa.column("rag_dept")
    )
    for name, dept in (
        ("[Démo] Génie logiciel et IA", "tic"),
        ("[Démo] Cycle préparatoire scientifique", "prepa"),
    ):
        op.execute(
            programs.update()
            .where(programs.c.institution == "IIT", programs.c.name == name)
            .values(rag_dept=dept)
        )


def downgrade():
    with op.batch_alter_table("programs") as batch:
        batch.drop_column("rag_dept")
