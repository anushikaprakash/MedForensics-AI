"""Add persisted user notification preferences."""

from alembic import op
import sqlalchemy as sa


revision = "n30a20261019"
down_revision = "m29a20261010"
branch_labels = None
depends_on = None


def upgrade():
    # SQLite supports ADD COLUMN directly.  Batch mode rebuilds the users table,
    # which is unsafe here because many forensic records reference users.
    op.add_column("users", sa.Column("notify_case_updates", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("users", sa.Column("notify_evidence_analysis", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("users", sa.Column("notify_team_activity", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("users", sa.Column("notify_system_alerts", sa.Boolean(), nullable=False, server_default=sa.true()))


def downgrade():
    op.drop_column("users", "notify_system_alerts")
    op.drop_column("users", "notify_team_activity")
    op.drop_column("users", "notify_evidence_analysis")
    op.drop_column("users", "notify_case_updates")
