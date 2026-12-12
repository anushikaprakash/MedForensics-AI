"""Add MFAI-Core v4 sequence-run and event-membership persistence."""

from alembic import op
import sqlalchemy as sa


revision = "m29a20261010"
down_revision = "m28a20260928"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "mfai_sequence_run_sequences",
        sa.Column("year", sa.Integer(), primary_key=True),
        sa.Column("last_number", sa.Integer(), nullable=False),
    )
    op.create_table(
        "mfai_sequence_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("run_reference", sa.String(18), nullable=False),
        sa.Column("case_id", sa.Integer(), nullable=False),
        sa.Column("model_name", sa.String(80), nullable=False),
        sa.Column("model_version", sa.String(30), nullable=False),
        sa.Column("model_hash", sa.String(64), nullable=False),
        sa.Column("context_fingerprint", sa.String(64), nullable=False),
        sa.Column("sequence_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sequence_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("event_count", sa.Integer(), nullable=False),
        sa.Column("event_ids_json", sa.Text(), nullable=False),
        sa.Column("evidence_ids_json", sa.Text(), nullable=False),
        sa.Column("entities_json", sa.Text(), nullable=False),
        sa.Column("predicted_class", sa.String(60), nullable=False),
        sa.Column("class_scores_json", sa.Text(), nullable=False),
        sa.Column("attack_chain_probability", sa.Float(), nullable=False),
        sa.Column("correlation_state", sa.String(40), nullable=False),
        sa.Column("important_transitions_json", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("review_required", sa.Boolean(), nullable=False),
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
        sa.ForeignKeyConstraint(["operator_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("run_reference", name="uq_mfai_sequence_run_reference"),
        sa.UniqueConstraint(
            "case_id", "model_hash", "context_fingerprint",
            name="uq_mfai_sequence_case_model_context",
        ),
        sa.CheckConstraint("status IN ('Completed','Failed')", name="ck_mfai_sequence_status"),
        sa.CheckConstraint(
            "review_state IN ('UNREVIEWED','SUPPORTED','NOT_SUPPORTED','INCONCLUSIVE')",
            name="ck_mfai_sequence_review_state",
        ),
    )
    for column in (
        "run_reference", "case_id", "model_version", "model_hash", "context_fingerprint",
        "sequence_start", "sequence_end", "predicted_class", "correlation_state", "status",
        "operator_user_id", "review_state", "reviewed_by_user_id", "created_at",
    ):
        op.create_index(
            f"ix_mfai_sequence_runs_{column}", "mfai_sequence_runs", [column],
            unique=(column == "run_reference"),
        )
    op.create_table(
        "mfai_sequence_event_links",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("normalized_event_id", sa.Integer(), nullable=False),
        sa.Column("evidence_id", sa.Integer(), nullable=False),
        sa.Column("sequence_position", sa.Integer(), nullable=False),
        sa.Column("membership_probability", sa.Float(), nullable=False),
        sa.Column("membership_state", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["mfai_sequence_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["normalized_event_id"], ["normalized_events.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("run_id", "normalized_event_id", name="uq_mfai_sequence_run_event"),
        sa.UniqueConstraint("run_id", "sequence_position", name="uq_mfai_sequence_run_position"),
        sa.CheckConstraint(
            "membership_state IN ('NO','UNCERTAIN','YES')",
            name="ck_mfai_sequence_membership_state",
        ),
    )
    for column in ("run_id", "normalized_event_id", "evidence_id", "membership_state"):
        op.create_index(
            f"ix_mfai_sequence_event_links_{column}",
            "mfai_sequence_event_links", [column], unique=False,
        )


def downgrade():
    op.drop_table("mfai_sequence_event_links")
    op.drop_table("mfai_sequence_runs")
    op.drop_table("mfai_sequence_run_sequences")
