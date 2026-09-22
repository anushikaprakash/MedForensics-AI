"""Add Digital Twin artifact-to-evidence provenance links.

Revision ID: f19a20260902
Revises: e18a20260902
Create Date: 2026-09-02
"""

from alembic import op
import sqlalchemy as sa

revision = "f19a20260902"
down_revision = "e18a20260902"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "digital_twin_artifact_imports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("simulation_session_id", sa.Integer(), nullable=False),
        sa.Column("case_id", sa.Integer(), nullable=False),
        sa.Column("evidence_id", sa.Integer(), nullable=False),
        sa.Column("artifact_id", sa.String(80), nullable=False),
        sa.Column("artifact_sha256", sa.String(64), nullable=False),
        sa.Column("generated_filename", sa.String(255), nullable=False),
        sa.Column("source_category", sa.String(40), nullable=False),
        sa.Column("imported_by_id", sa.Integer()),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["simulation_session_id"], ["simulation_sessions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["imported_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("evidence_id"),
        sa.UniqueConstraint("case_id", "artifact_id", "artifact_sha256", name="uq_case_artifact_import"),
    )
    for column in ("simulation_session_id", "case_id", "evidence_id", "artifact_id", "artifact_sha256", "imported_by_id"):
        op.create_index(
            f"ix_digital_twin_artifact_imports_{column}",
            "digital_twin_artifact_imports", [column], unique=column == "evidence_id",
        )


def downgrade():
    op.drop_table("digital_twin_artifact_imports")
