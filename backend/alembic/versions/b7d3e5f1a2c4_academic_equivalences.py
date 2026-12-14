"""Academic equivalence requests, curriculum reference and matches (SA-69).

Revision ID: b7d3e5f1a2c4
Revises: a9c2d4e6f810
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b7d3e5f1a2c4"
down_revision: Union[str, None] = "a9c2d4e6f810"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "curriculum_subjects",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "program_id",
            sa.Integer(),
            sa.ForeignKey("programs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code", sa.String(length=30), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("semester", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("credits", sa.Float(), nullable=True),
        sa.Column("hours", sa.Float(), nullable=True),
        sa.Column("keywords", sa.JSON(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_curriculum_subjects_program_id", "curriculum_subjects", ["program_id"]
    )

    op.create_table(
        "equivalence_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("program_id", sa.Integer(), sa.ForeignKey("programs.id"), nullable=False),
        sa.Column("origin_institution", sa.String(length=200), nullable=False),
        sa.Column("origin_program", sa.String(length=200), nullable=False),
        sa.Column("origin_country", sa.String(length=80), nullable=True),
        sa.Column("origin_level", sa.String(length=80), nullable=True),
        sa.Column("requested_level", sa.String(length=80), nullable=True),
        sa.Column("motivation", sa.Text(), nullable=True),
        sa.Column("consent", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="brouillon"),
        sa.Column("analysis_summary", sa.JSON(), nullable=True),
        sa.Column("analyzed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("transcript_filename", sa.String(length=255), nullable=True),
        sa.Column("transcript_content", sa.LargeBinary(), nullable=True),
        sa.Column("decision", sa.String(length=20), nullable=True),
        sa.Column("decision_comment", sa.Text(), nullable=True),
        sa.Column("admitted_level", sa.String(length=80), nullable=True),
        sa.Column("decided_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_equivalence_requests_user_id", "equivalence_requests", ["user_id"]
    )

    op.create_table(
        "equivalence_subjects",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "request_id",
            sa.Integer(),
            sa.ForeignKey("equivalence_requests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("code", sa.String(length=30), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("year_label", sa.String(length=40), nullable=True),
        sa.Column("credits", sa.Float(), nullable=True),
        sa.Column("hours", sa.Float(), nullable=True),
        sa.Column("grade", sa.Float(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_equivalence_subjects_request_id", "equivalence_subjects", ["request_id"]
    )

    op.create_table(
        "equivalence_matches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "request_id",
            sa.Integer(),
            sa.ForeignKey("equivalence_requests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "curriculum_subject_id",
            sa.Integer(),
            sa.ForeignKey("curriculum_subjects.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("target_name", sa.String(length=200), nullable=False),
        sa.Column("target_code", sa.String(length=30), nullable=True),
        sa.Column("target_semester", sa.Integer(), nullable=True),
        sa.Column("target_credits", sa.Float(), nullable=True),
        sa.Column("target_hours", sa.Float(), nullable=True),
        sa.Column("source_subject_ids", sa.JSON(), nullable=True),
        sa.Column("similarity", sa.Float(), nullable=True),
        sa.Column("coverage", sa.Float(), nullable=True),
        sa.Column("grade", sa.Float(), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("auto_status", sa.String(length=20), nullable=False),
        sa.Column("reasons", sa.JSON(), nullable=True),
        sa.Column("final_status", sa.String(length=20), nullable=True),
        sa.Column("reviewer_comment", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_equivalence_matches_request_id", "equivalence_matches", ["request_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_equivalence_matches_request_id", table_name="equivalence_matches")
    op.drop_table("equivalence_matches")
    op.drop_index("ix_equivalence_subjects_request_id", table_name="equivalence_subjects")
    op.drop_table("equivalence_subjects")
    op.drop_index("ix_equivalence_requests_user_id", table_name="equivalence_requests")
    op.drop_table("equivalence_requests")
    op.drop_index("ix_curriculum_subjects_program_id", table_name="curriculum_subjects")
    op.drop_table("curriculum_subjects")
