"""Add continuous monitoring and incident inbox persistence."""

from alembic import op
import sqlalchemy as sa


revision = "k24a20260923"
down_revision = "j23a20260922"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("cases", sa.Column("origin", sa.String(30), nullable=False, server_default="Manual"))
    op.create_index("ix_cases_origin", "cases", ["origin"])
    op.create_table(
        "monitoring_collectors",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("provider_id", sa.String(40), nullable=False),
        sa.Column("display_name", sa.String(100), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("cursor", sa.Integer(), nullable=False),
        sa.Column("poll_requested", sa.Boolean(), nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True)),
        sa.Column("last_success_at", sa.DateTime(timezone=True)),
        sa.Column("error_summary", sa.Text()),
        sa.Column("received_count", sa.Integer(), nullable=False),
        sa.Column("normalized_count", sa.Integer(), nullable=False),
        sa.Column("failed_count", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("provider_id"),
    )
    for column in ("provider_id", "status"):
        op.create_index(f"ix_monitoring_collectors_{column}", "monitoring_collectors", [column])
    op.create_table(
        "monitoring_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("provider_id", sa.String(40), nullable=False),
        sa.Column("external_event_id", sa.String(100), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("event_timestamp", sa.DateTime(timezone=True)),
        sa.Column("source_type", sa.String(40)),
        sa.Column("source_system", sa.String(150)),
        sa.Column("identity", sa.String(150)),
        sa.Column("hostname", sa.String(150)),
        sa.Column("device_id", sa.String(150)),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("action", sa.String(150)),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("raw_payload_json", sa.Text(), nullable=False),
        sa.Column("processing_state", sa.String(24), nullable=False),
        sa.Column("rule_state", sa.String(24), nullable=False),
        sa.Column("mfai_state", sa.String(24), nullable=False),
        sa.Column("error_summary", sa.Text()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("frozen", sa.Boolean(), nullable=False),
        sa.Column("evidence_id", sa.Integer()),
        sa.Column("normalized_event_id", sa.Integer()),
        sa.Column("mfai_run_id", sa.Integer()),
        sa.ForeignKeyConstraint(["evidence_id"], ["evidence.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["normalized_event_id"], ["normalized_events.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["mfai_run_id"], ["mfai_analysis_runs.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("provider_id", "external_event_id", name="uq_monitoring_provider_event"),
    )
    for column in ("provider_id", "external_event_id", "received_at", "event_timestamp", "source_system", "identity", "category", "severity", "processing_state", "rule_state", "mfai_state", "expires_at", "frozen", "evidence_id", "normalized_event_id", "mfai_run_id"):
        op.create_index(f"ix_monitoring_events_{column}", "monitoring_events", [column])
    op.create_table("incident_sequences", sa.Column("year", sa.Integer(), primary_key=True), sa.Column("last_number", sa.Integer(), nullable=False))
    op.create_table(
        "incident_candidates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("incident_number", sa.String(18), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("first_seen", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen", sa.DateTime(timezone=True), nullable=False),
        sa.Column("systems_json", sa.Text(), nullable=False),
        sa.Column("mfai_classes_json", sa.Text(), nullable=False),
        sa.Column("correlation_basis_json", sa.Text(), nullable=False),
        sa.Column("event_count", sa.Integer(), nullable=False),
        sa.Column("finding_count", sa.Integer(), nullable=False),
        sa.Column("evidence_count", sa.Integer(), nullable=False),
        sa.Column("case_id", sa.Integer()),
        sa.Column("preserved_evidence_id", sa.Integer()),
        sa.Column("reviewed_by_id", sa.Integer()),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("auto_created", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["preserved_evidence_id"], ["evidence.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("incident_number"),
    )
    for column in ("incident_number", "status", "severity", "first_seen", "last_seen", "case_id", "preserved_evidence_id", "reviewed_by_id"):
        op.create_index(f"ix_incident_candidates_{column}", "incident_candidates", [column])
    op.create_table(
        "incident_event_links", sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("incident_id", sa.Integer(), nullable=False), sa.Column("monitoring_event_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["incident_id"], ["incident_candidates.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["monitoring_event_id"], ["monitoring_events.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("incident_id", "monitoring_event_id", name="uq_incident_monitoring_event"),
    )
    op.create_index("ix_incident_event_links_incident_id", "incident_event_links", ["incident_id"])
    op.create_index("ix_incident_event_links_monitoring_event_id", "incident_event_links", ["monitoring_event_id"])
    op.create_table(
        "incident_finding_links", sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("incident_id", sa.Integer(), nullable=False), sa.Column("finding_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["incident_id"], ["incident_candidates.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["finding_id"], ["forensic_findings.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("incident_id", "finding_id", name="uq_incident_finding"),
    )
    op.create_index("ix_incident_finding_links_incident_id", "incident_finding_links", ["incident_id"])
    op.create_index("ix_incident_finding_links_finding_id", "incident_finding_links", ["finding_id"])
    op.create_table(
        "incident_mfai_links", sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("incident_id", sa.Integer(), nullable=False), sa.Column("mfai_run_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["incident_id"], ["incident_candidates.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["mfai_run_id"], ["mfai_analysis_runs.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("incident_id", "mfai_run_id", name="uq_incident_mfai"),
    )
    op.create_index("ix_incident_mfai_links_incident_id", "incident_mfai_links", ["incident_id"])
    op.create_index("ix_incident_mfai_links_mfai_run_id", "incident_mfai_links", ["mfai_run_id"])
    # A nullable application-validated reference avoids a circular DDL rebuild
    # (cases <-> incidents) that SQLite cannot perform with FK enforcement on.
    op.add_column("cases", sa.Column("source_incident_id", sa.Integer()))
    op.create_index("ix_cases_source_incident_id", "cases", ["source_incident_id"])


def downgrade():
    op.drop_index("ix_cases_source_incident_id", table_name="cases")
    op.drop_column("cases", "source_incident_id")
    for table in ("incident_mfai_links", "incident_finding_links", "incident_event_links", "incident_candidates", "incident_sequences", "monitoring_events", "monitoring_collectors"):
        op.drop_table(table)
    op.drop_index("ix_cases_origin", table_name="cases")
    op.drop_column("cases", "origin")
