"""add ai metadata to check_results

Revision ID: b3a9c1e2d4f5
Revises: 8872e4579c32
Create Date: 2026-02-04
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "b3a9c1e2d4f5"
down_revision = "8872e4579c32"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("check_results", sa.Column("ai_confidence", sa.String(length=20), nullable=True))
    op.add_column("check_results", sa.Column("ai_method", sa.String(length=50), nullable=True))
    op.add_column("check_results", sa.Column("ai_highlights", sa.JSON(), nullable=True))
    op.add_column("check_results", sa.Column("ai_sentences", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("check_results", "ai_sentences")
    op.drop_column("check_results", "ai_highlights")
    op.drop_column("check_results", "ai_method")
    op.drop_column("check_results", "ai_confidence")
