"""Add the authorized connected-application investigation workspace."""

from alembic import op
import sqlalchemy as sa


revision = "l25a20260927"
down_revision = "k24a20260923"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "connected_investigation_sequences",
        sa.Column("year", sa.Integer(), primary_key=True),
        sa.Column("last_number", sa.Integer(), nullable=False),
    )
    op.create_table(
        "connected_investigations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("investigation_reference", sa.String(18), nullable=False, unique=True),
        sa.Column("case_id", sa.Integer(), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("application_name", sa.String(150), nullable=False),
        sa.Column("application_url", sa.String(500), nullable=False),
        sa.Column("connection_type", sa.String(30), nullable=False),
        sa.Column("connection_status", sa.String(20), nullable=False, server_default="NOT_CHECKED"),
        sa.Column("connector_provider", sa.String(80)),
        sa.Column("connector_checked_at", sa.DateTime(timezone=True)),
        sa.Column("authorization_confirmed", sa.Boolean(), nullable=False),
        sa.Column("authorization_confirmed_by", sa.String(120), nullable=False),
        sa.Column("authorization_confirmed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("analysis_status", sa.String(40), nullable=False, server_default="NOT_STARTED"),
        sa.Column("analysis_started_at", sa.DateTime(timezone=True)),
        sa.Column("analysis_completed_at", sa.DateTime(timezone=True)),
        sa.Column("source_run_reference", sa.String(40)),
        sa.Column("package_import_id", sa.Integer(), sa.ForeignKey("meridian_package_imports.id", ondelete="SET NULL")),
        sa.Column("tool_status_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("combined_summary_json", sa.Text()),
        sa.Column("assessment_text", sa.Text()),
        sa.Column("human_review_state", sa.String(20), nullable=False, server_default="PENDING"),
        sa.Column("human_review_note", sa.Text()),
        sa.Column("reviewed_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("reviewer_snapshot", sa.String(120)),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("report_run_id", sa.Integer(), sa.ForeignKey("report_generation_runs.id", ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("connection_type IN ('CONNECTED_APPLICATION','URL_ONLY_LIMITED')", name="ck_connected_investigations_connection_type"),
        sa.CheckConstraint("connection_status IN ('NOT_CHECKED','CONNECTED','LIMITED','FAILED')", name="ck_connected_investigations_connection_status"),
        sa.CheckConstraint("analysis_status IN ('NOT_STARTED','RUNNING','COMPLETED','COMPLETED_WITH_WARNINGS','FAILED')", name="ck_connected_investigations_analysis_status"),
        sa.CheckConstraint("human_review_state IN ('PENDING','SUPPORTED','NOT_SUPPORTED','INCONCLUSIVE')", name="ck_connected_investigations_human_review"),
    )
    for column in (
        "investigation_reference", "case_id", "connection_type", "connection_status",
        "analysis_status", "source_run_reference", "package_import_id",
        "human_review_state", "reviewed_by_user_id", "report_run_id", "created_at",
    ):
        op.create_index(f"ix_connected_investigations_{column}", "connected_investigations", [column])


def downgrade():
    op.drop_table("connected_investigations")
    op.drop_table("connected_investigation_sequences")
