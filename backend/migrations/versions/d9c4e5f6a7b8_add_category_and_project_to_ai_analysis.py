"""add category and project_id columns to ai_analysis

Revision ID: d9c4e5f6a7b8
Revises: f8b3c2d1e4a6
Create Date: 2026-12-20 18:30:00.000000.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'd9c4e5f6a7b8'
down_revision = '8a3b5c7d9e0f'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('ai_analysis', sa.Column('category', sa.String(length=50), nullable=True, server_default='Unclassified'))
    op.add_column('ai_analysis', sa.Column('project_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_ai_analysis_project_id'), 'ai_analysis', ['project_id'], unique=False)


def downgrade():
    op.drop_index(op.f('ix_ai_analysis_project_id'), table_name='ai_analysis')
    op.drop_column('ai_analysis', 'project_id')
    op.drop_column('ai_analysis', 'category')