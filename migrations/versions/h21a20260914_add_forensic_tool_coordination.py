"""Add case-scoped external forensic tool runs and derived artifacts."""

from alembic import op
import sqlalchemy as sa

revision = "h21a20260914"
down_revision = "g20a20260906"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("forensic_tool_run_sequences", sa.Column("year", sa.Integer(), primary_key=True), sa.Column("last_number", sa.Integer(), nullable=False))
    op.create_table(
        "forensic_tool_runs",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("run_reference", sa.String(17), nullable=False, unique=True),
        sa.Column("case_id", sa.Integer(), nullable=False), sa.Column("evidence_id", sa.Integer(), nullable=False),
        sa.Column("tool_id", sa.String(30), nullable=False), sa.Column("tool_name", sa.String(80), nullable=False),
        sa.Column("tool_version", sa.String(40)), sa.Column("invocation_type", sa.String(30), nullable=False),
        sa.Column("status", sa.String(35), nullable=False), sa.Column("operator_user_id", sa.Integer()),
        sa.Column("operator_snapshot", sa.String(120), nullable=False), sa.Column("selected_operation", sa.String(80)),
        sa.Column("input_sha256", sa.String(64), nullable=False), sa.Column("post_run_sha256", sa.String(64)),
        sa.Column("input_integrity_status", sa.String(20), nullable=False), sa.Column("workspace_reference", sa.String(80), nullable=False, unique=True),
        sa.Column("summary", sa.Text()), sa.Column("structured_result_json", sa.Text()), sa.Column("result_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("actual_execution", sa.Boolean(), nullable=False, server_default=sa.false()), sa.Column("error_summary", sa.Text()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False), sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["operator_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.CheckConstraint("status IN ('Prepared','Running','Awaiting External Analysis','Awaiting Import','Completed','Completed With Warnings','Failed','Unavailable')", name="ck_forensic_tool_runs_status"),
    )
    op.create_table(
        "forensic_tool_artifacts",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("artifact_reference", sa.String(25), nullable=False, unique=True),
        sa.Column("run_id", sa.Integer(), nullable=False), sa.Column("case_id", sa.Integer(), nullable=False), sa.Column("evidence_id", sa.Integer(), nullable=False),
        sa.Column("artifact_type", sa.String(50), nullable=False), sa.Column("storage_filename", sa.String(120), nullable=False),
        sa.Column("media_type", sa.String(120), nullable=False), sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("sha256_hash", sa.String(64), nullable=False), sa.Column("parser_name", sa.String(80), nullable=False),
        sa.Column("is_derived", sa.Boolean(), nullable=False, server_default=sa.true()), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["forensic_tool_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"], ondelete="RESTRICT"),
    )
    op.create_table(
        "forensic_tool_custody_events",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(80), nullable=False), sa.Column("actor", sa.String(120), nullable=False),
        sa.Column("detail", sa.Text()), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["forensic_tool_runs.id"], ondelete="CASCADE"),
    )
    for table, columns in {
        "forensic_tool_runs": ("run_reference", "case_id", "evidence_id", "tool_id", "status", "operator_user_id", "input_sha256", "started_at"),
        "forensic_tool_artifacts": ("artifact_reference", "run_id", "case_id", "evidence_id", "sha256_hash"),
        "forensic_tool_custody_events": ("run_id", "created_at"),
    }.items():
        for column in columns:
            op.create_index(f"ix_{table}_{column}", table, [column])


def downgrade():
    op.drop_table("forensic_tool_custody_events")
    op.drop_table("forensic_tool_artifacts")
    op.drop_table("forensic_tool_runs")
    op.drop_table("forensic_tool_run_sequences")
