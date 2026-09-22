"""Add persistent MFAI-Core v3 runs, reviews, and reanalysis lineage."""

from alembic import op
import sqlalchemy as sa

revision = "i22a20260921"
down_revision = "h21a20260914"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mfai_analysis_run_sequences",
        sa.Column("year", sa.Integer(), primary_key=True),
        sa.Column("last_number", sa.Integer(), nullable=False),
    )
    op.create_table(
        "mfai_analysis_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("run_reference", sa.String(16), nullable=False),
        sa.Column("case_id", sa.Integer(), nullable=False),
        sa.Column("normalized_event_id", sa.Integer(), nullable=False),
        sa.Column("evidence_id", sa.Integer(), nullable=False),
        sa.Column("supersedes_run_id", sa.Integer()),
        sa.Column("reanalysis_number", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("model_name", sa.String(40), nullable=False),
        sa.Column("model_version", sa.String(20), nullable=False),
        sa.Column("model_hash", sa.String(64), nullable=False),
        sa.Column("feature_contract_hash", sa.String(64), nullable=False),
        sa.Column("preprocessing_hash", sa.String(64), nullable=False),
        sa.Column("calibration_hash", sa.String(64), nullable=False),
        sa.Column("context_cutoff", sa.DateTime(timezone=True), nullable=False),
        sa.Column("context_snapshot_hash", sa.String(64), nullable=False),
        sa.Column("context_event_count", sa.Integer(), nullable=False),
        sa.Column("predicted_class", sa.String(60), nullable=False),
        sa.Column("class_scores_json", sa.Text(), nullable=False),
        sa.Column("calibrated_confidence", sa.Float(), nullable=False),
        sa.Column("confidence_flag", sa.String(40), nullable=False),
        sa.Column("explanation_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("error_summary", sa.Text()),
        sa.Column("operator_user_id", sa.Integer()),
        sa.Column("operator_snapshot", sa.String(120), nullable=False),
        sa.Column("review_state", sa.String(20), nullable=False),
        sa.Column("review_note", sa.Text()),
        sa.Column("reviewed_by_user_id", sa.Integer()),
        sa.Column("reviewer_snapshot", sa.String(120)),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["normalized_event_id"], ["normalized_events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["supersedes_run_id"], ["mfai_analysis_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["operator_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("run_reference", name="uq_mfai_run_reference"),
        sa.UniqueConstraint("normalized_event_id", "model_hash", "context_snapshot_hash", "reanalysis_number", name="uq_mfai_event_model_context_revision"),
        sa.CheckConstraint("status IN ('Completed','Failed')", name="ck_mfai_analysis_status"),
        sa.CheckConstraint("review_state IN ('UNREVIEWED','SUPPORTED','NOT_SUPPORTED','INCONCLUSIVE')", name="ck_mfai_review_state"),
    )
    for column in ("run_reference", "case_id", "normalized_event_id", "evidence_id", "supersedes_run_id", "model_version", "model_hash", "context_cutoff", "context_snapshot_hash", "predicted_class", "confidence_flag", "status", "operator_user_id", "review_state", "reviewed_by_user_id", "created_at"):
        op.create_index(f"ix_mfai_analysis_runs_{column}", "mfai_analysis_runs", [column], unique=(column == "run_reference"))
    # h21 declared these ORM indexes unique but created non-unique indexes.
    op.drop_index("ix_forensic_tool_runs_run_reference", table_name="forensic_tool_runs")
    op.create_index("ix_forensic_tool_runs_run_reference", "forensic_tool_runs", ["run_reference"], unique=True)
    op.drop_index("ix_forensic_tool_artifacts_artifact_reference", table_name="forensic_tool_artifacts")
    op.create_index("ix_forensic_tool_artifacts_artifact_reference", "forensic_tool_artifacts", ["artifact_reference"], unique=True)


def downgrade():
    op.drop_index("ix_forensic_tool_artifacts_artifact_reference", table_name="forensic_tool_artifacts")
    op.create_index("ix_forensic_tool_artifacts_artifact_reference", "forensic_tool_artifacts", ["artifact_reference"])
    op.drop_index("ix_forensic_tool_runs_run_reference", table_name="forensic_tool_runs")
    op.create_index("ix_forensic_tool_runs_run_reference", "forensic_tool_runs", ["run_reference"])
    op.drop_table("mfai_analysis_runs")
    op.drop_table("mfai_analysis_run_sequences")
