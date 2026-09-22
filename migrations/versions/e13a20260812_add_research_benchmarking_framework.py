"""Add isolated Phase 13 research benchmarking framework.

Revision ID: e13a20260812
Revises: d12a20260812
Create Date: 2026-08-12
"""

from alembic import op
import sqlalchemy as sa

revision = "e13a20260812"
down_revision = "d12a20260812"
branch_labels = None
depends_on = None


def upgrade():
    # A previously interrupted SQLite batch migration may leave this inert copy.
    op.execute("DROP TABLE IF EXISTS _alembic_tmp_cases")
    op.add_column("cases", sa.Column("is_research_case", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_index("ix_cases_is_research_case", "cases", ["is_research_case"], unique=False)

    op.create_table("research_sequences",
        sa.Column("kind", sa.String(20), primary_key=True), sa.Column("year", sa.Integer(), primary_key=True),
        sa.Column("last_number", sa.Integer(), nullable=False))
    op.create_table("synthetic_scenarios",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("scenario_code", sa.String(30), nullable=False),
        sa.Column("name", sa.String(160), nullable=False), sa.Column("category", sa.String(60), nullable=False),
        sa.Column("difficulty", sa.String(20), nullable=False), sa.Column("description", sa.Text(), nullable=False),
        sa.Column("expected_incident_type", sa.String(40), nullable=False), sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("ground_truth_version", sa.String(20), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("difficulty IN ('Basic','Intermediate','Advanced')", name="ck_scenario_difficulty"),
        sa.UniqueConstraint("scenario_code"))
    op.create_index("ix_synthetic_scenarios_scenario_code", "synthetic_scenarios", ["scenario_code"])
    op.create_index("ix_synthetic_scenarios_category", "synthetic_scenarios", ["category"])
    op.create_table("research_experiments",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("experiment_reference", sa.String(16), nullable=False),
        sa.Column("name", sa.String(160), nullable=False), sa.Column("description", sa.Text()),
        sa.Column("experiment_type", sa.String(50), nullable=False), sa.Column("scenario_id", sa.Integer(), sa.ForeignKey("synthetic_scenarios.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("random_seed", sa.Integer(), nullable=False), sa.Column("run_count", sa.Integer(), nullable=False),
        sa.Column("dataset_size", sa.String(20), nullable=False), sa.Column("ai_mode", sa.String(30), nullable=False),
        sa.Column("replay_mode", sa.String(20), nullable=False), sa.Column("modules_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False), sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)), sa.Column("application_version", sa.String(20), nullable=False),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")), sa.Column("created_by", sa.String(120), nullable=False),
        sa.Column("manual_baseline_ms", sa.Integer()), sa.Column("notes", sa.Text()), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('Created','Running','Completed','Completed With Warnings','Failed')", name="ck_research_experiment_status"),
        sa.UniqueConstraint("experiment_reference"))
    for name, cols in (("ix_research_experiments_experiment_reference", ["experiment_reference"]), ("ix_research_experiments_scenario_id", ["scenario_id"]), ("ix_research_experiments_status", ["status"]), ("ix_research_experiments_created_by_id", ["created_by_id"])):
        op.create_index(name, "research_experiments", cols)
    op.create_table("research_experiment_runs",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("run_reference", sa.String(18), nullable=False),
        sa.Column("experiment_id", sa.Integer(), sa.ForeignKey("research_experiments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("case_id", sa.Integer(), sa.ForeignKey("cases.id", ondelete="SET NULL")),
        sa.Column("scenario_id", sa.Integer(), sa.ForeignKey("synthetic_scenarios.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("run_number", sa.Integer(), nullable=False), sa.Column("random_seed", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False), sa.Column("started_at", sa.DateTime(timezone=True)), sa.Column("completed_at", sa.DateTime(timezone=True)), sa.Column("duration_ms", sa.Integer()),
        *[sa.Column(name, sa.Text()) for name in ("parser_result", "timeline_result", "detection_result", "claim_result", "ai_result", "report_result", "performance_result", "traceability_result")],
        sa.Column("warning_count", sa.Integer(), nullable=False), sa.Column("error_count", sa.Integer(), nullable=False), sa.Column("warning_summary", sa.Text()), sa.Column("error_summary", sa.Text()),
        sa.Column("artifact_directory", sa.String(255)), sa.Column("ground_truth_hash", sa.String(64)), sa.Column("dataset_hash", sa.String(64)), sa.Column("result_hash", sa.String(64)), sa.Column("manifest_hash", sa.String(64)),
        sa.Column("replay_status", sa.String(20), nullable=False), sa.Column("replay_position", sa.Integer(), nullable=False), sa.Column("replay_speed", sa.String(10), nullable=False), sa.Column("simulated_time", sa.DateTime(timezone=True)), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('Created','Running','Completed','Completed With Warnings','Failed')", name="ck_research_run_status"),
        sa.UniqueConstraint("run_reference"), sa.UniqueConstraint("case_id"), sa.UniqueConstraint("experiment_id", "run_number", name="uq_research_experiment_run_number"))
    for name, cols in (("ix_research_experiment_runs_run_reference", ["run_reference"]), ("ix_research_experiment_runs_experiment_id", ["experiment_id"]), ("ix_research_experiment_runs_case_id", ["case_id"]), ("ix_research_experiment_runs_scenario_id", ["scenario_id"]), ("ix_research_experiment_runs_status", ["status"])):
        op.create_index(name, "research_experiment_runs", cols)
    op.create_table("research_metric_results",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("experiment_run_id", sa.Integer(), sa.ForeignKey("research_experiment_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("metric_category", sa.String(40), nullable=False), sa.Column("metric_name", sa.String(80), nullable=False), sa.Column("metric_value", sa.Float()), sa.Column("numerator", sa.Float()), sa.Column("denominator", sa.Float()), sa.Column("unit", sa.String(30), nullable=False), sa.Column("calculation_method", sa.Text(), nullable=False), sa.Column("notes", sa.Text()), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("experiment_run_id", "metric_category", "metric_name", name="uq_research_run_metric"))
    for name, cols in (("ix_research_metric_results_experiment_run_id", ["experiment_run_id"]), ("ix_research_metric_results_metric_category", ["metric_category"]), ("ix_research_metric_results_metric_name", ["metric_name"])):
        op.create_index(name, "research_metric_results", cols)
    op.create_table("research_ground_truth_records",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("scenario_id", sa.Integer(), sa.ForeignKey("synthetic_scenarios.id", ondelete="RESTRICT"), nullable=False), sa.Column("experiment_run_id", sa.Integer(), sa.ForeignKey("research_experiment_runs.id", ondelete="CASCADE"), nullable=False), sa.Column("truth_type", sa.String(40), nullable=False), sa.Column("reference_key", sa.String(160), nullable=False), sa.Column("expected_value", sa.Text()), sa.Column("expected_timestamp", sa.DateTime(timezone=True)), sa.Column("expected_category", sa.String(40)), sa.Column("expected_severity", sa.String(20)), sa.Column("expected_detection_rule", sa.String(30)), sa.Column("metadata_json", sa.Text(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False), sa.UniqueConstraint("experiment_run_id", "truth_type", "reference_key", name="uq_research_run_truth"))
    for name, cols in (("ix_research_ground_truth_records_scenario_id", ["scenario_id"]), ("ix_research_ground_truth_records_experiment_run_id", ["experiment_run_id"]), ("ix_research_ground_truth_records_truth_type", ["truth_type"]), ("ix_research_ground_truth_records_expected_detection_rule", ["expected_detection_rule"])):
        op.create_index(name, "research_ground_truth_records", cols)
    op.create_table("research_error_analysis",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("experiment_run_id", sa.Integer(), sa.ForeignKey("research_experiment_runs.id", ondelete="CASCADE"), nullable=False), sa.Column("category", sa.String(40), nullable=False), sa.Column("expected_result", sa.Text()), sa.Column("actual_result", sa.Text()), sa.Column("source_records_json", sa.Text(), nullable=False), sa.Column("possible_cause", sa.Text()), sa.Column("researcher_note", sa.Text()), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_research_error_analysis_experiment_run_id", "research_error_analysis", ["experiment_run_id"])
    op.create_index("ix_research_error_analysis_category", "research_error_analysis", ["category"])


def downgrade():
    op.drop_table("research_error_analysis")
    op.drop_table("research_ground_truth_records")
    op.drop_table("research_metric_results")
    op.drop_table("research_experiment_runs")
    op.drop_table("research_experiments")
    op.drop_table("synthetic_scenarios")
    op.drop_table("research_sequences")
    with op.batch_alter_table("cases") as batch:
        batch.drop_index("ix_cases_is_research_case")
        batch.drop_column("is_research_case")
