"""add master profile fields

Revision ID: e1f2a3b4c5d6
Revises: b8c4d2e6f701
Create Date: 2026-12-05
"""
from alembic import op
import sqlalchemy as sa

revision = 'e1f2a3b4c5d6'
down_revision = 'b8c4d2e6f701'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('profiles', sa.Column('master_name', sa.String(160), nullable=True))
    op.add_column('profiles', sa.Column('master_institution', sa.String(160), nullable=True))
    op.add_column('profiles', sa.Column('master_year', sa.Integer(), nullable=True))
    op.add_column('profiles', sa.Column('master_average', sa.Float(), nullable=True))
    op.add_column('profiles', sa.Column('master_subject_grades', sa.JSON(), nullable=True))


def downgrade():
    op.drop_column('profiles', 'master_subject_grades')
    op.drop_column('profiles', 'master_average')
    op.drop_column('profiles', 'master_year')
    op.drop_column('profiles', 'master_institution')
    op.drop_column('profiles', 'master_name')
