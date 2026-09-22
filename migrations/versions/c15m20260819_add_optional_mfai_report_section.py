"""Add the optional MFAI-Core assistance report section.

Revision ID: c15m20260819
Revises: b16a20260816
"""

from alembic import op
import sqlalchemy as sa


revision = "c15m20260819"
down_revision = "b16a20260816"
branch_labels = None
depends_on = None


def upgrade():
    # SQLite supports ADD COLUMN for a NOT NULL column when a server default is
    # supplied. Avoid Alembic batch mode here: rebuilding the referenced
    # configuration table while foreign keys are enabled can cascade-delete
    # existing report runs.
    op.add_column(
        "report_configurations",
        sa.Column(
            "include_mfai_assistance",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )


def downgrade():
    op.drop_column("report_configurations", "include_mfai_assistance")
