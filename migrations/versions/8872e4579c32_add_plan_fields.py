"""add_plan_fields

Revision ID: 8872e4579c32
Revises: 
Create Date: 2026-01-29 17:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision = '8872e4579c32'
down_revision = None # Will need to find the previous revision ID from the versions folder
branch_labels = None
depends_on = None


def upgrade():
    # Add new columns to plans table
    op.add_column('plans', sa.Column('duration_months', sa.Integer(), nullable=False, server_default='1'))
    op.add_column('plans', sa.Column('description', sa.String(length=255), nullable=True))
    op.add_column('plans', sa.Column('features', sa.String(length=1000), nullable=True))
    op.add_column('plans', sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'))
    op.add_column('plans', sa.Column('sort_order', sa.Integer(), nullable=False, server_default='0'))


def downgrade():
    op.drop_column('plans', 'sort_order')
    op.drop_column('plans', 'is_active')
    op.drop_column('plans', 'features')
    op.drop_column('plans', 'description')
    op.drop_column('plans', 'duration_months')
