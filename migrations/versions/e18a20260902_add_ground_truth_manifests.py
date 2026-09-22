"""Add protected ground-truth manifests.

Revision ID: e18a20260902
Revises: d17a20260902
Create Date: 2026-09-02
"""

from alembic import op
import sqlalchemy as sa

revision = "e18a20260902"
down_revision = "d17a20260902"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "ground_truth_manifests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("manifest_reference", sa.String(24), nullable=False),
        sa.Column("simulation_session_id", sa.Integer(), nullable=False),
        sa.Column("schema_version", sa.String(20), nullable=False),
        sa.Column("scenario_id", sa.String(30), nullable=False),
        sa.Column("scenario_version", sa.String(20), nullable=False),
        sa.Column("generator_version", sa.String(40), nullable=False),
        sa.Column("domain_version", sa.String(20), nullable=False),
        sa.Column("truth_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("integrity_sha256", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finalized_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("status IN ('DRAFT','FINALIZED')", name="ck_ground_truth_manifest_status"),
        sa.ForeignKeyConstraint(["simulation_session_id"], ["simulation_sessions.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("manifest_reference"),
        sa.UniqueConstraint("simulation_session_id"),
    )
    op.create_index("ix_ground_truth_manifests_manifest_reference", "ground_truth_manifests", ["manifest_reference"], unique=True)
    op.create_index("ix_ground_truth_manifests_simulation_session_id", "ground_truth_manifests", ["simulation_session_id"], unique=True)
    op.create_index("ix_ground_truth_manifests_scenario_id", "ground_truth_manifests", ["scenario_id"])
    op.create_index("ix_ground_truth_manifests_status", "ground_truth_manifests", ["status"])
    op.create_index("ix_ground_truth_manifests_integrity_sha256", "ground_truth_manifests", ["integrity_sha256"])


def downgrade():
    op.drop_table("ground_truth_manifests")
