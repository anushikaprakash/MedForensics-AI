"""Add deterministic normal-run provenance to simulation sessions.

Revision ID: d17a20260902
Revises: c15m20260819
Create Date: 2026-09-02
"""

from alembic import op
import sqlalchemy as sa


revision = "d17a20260902"
down_revision = "c15m20260819"
branch_labels = None
depends_on = None


def upgrade():
    # Direct ALTERs preserve existing sessions/telemetry on SQLite; rebuilding this
    # referenced table in batch mode could interact badly with foreign-key cascades.
    columns = (
        sa.Column("run_mode", sa.String(20), nullable=False, server_default="Scenario"),
        sa.Column("configuration_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("simulation_start", sa.DateTime(timezone=True)),
        sa.Column("requested_duration_seconds", sa.Integer()),
        sa.Column("event_volume", sa.String(10)),
        sa.Column("generator_version", sa.String(40)),
        sa.Column("domain_version", sa.String(20)),
        sa.Column("domain_fingerprint", sa.String(64)),
        sa.Column("reproducibility_fingerprint", sa.String(64)),
        sa.Column("event_stream_digest", sa.String(64)),
        sa.Column("failure_summary", sa.Text()),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    for column in columns:
        op.add_column("simulation_sessions", column)
    op.create_index("ix_simulation_sessions_run_mode", "simulation_sessions", ["run_mode"])
    op.create_index("ix_simulation_sessions_domain_fingerprint", "simulation_sessions", ["domain_fingerprint"])
    op.create_index("ix_simulation_sessions_reproducibility_fingerprint", "simulation_sessions", ["reproducibility_fingerprint"])


def downgrade():
    with op.batch_alter_table("simulation_sessions") as batch_op:
        batch_op.drop_index("ix_simulation_sessions_reproducibility_fingerprint")
        batch_op.drop_index("ix_simulation_sessions_domain_fingerprint")
        batch_op.drop_index("ix_simulation_sessions_run_mode")
        for name in (
            "is_synthetic", "failure_summary", "event_stream_digest",
            "reproducibility_fingerprint", "domain_fingerprint", "domain_version",
            "generator_version", "event_volume", "requested_duration_seconds",
            "simulation_start", "configuration_json", "run_mode",
        ):
            batch_op.drop_column(name)
