"""Add revocable forensic workers and bounded job leases."""

from alembic import op
import sqlalchemy as sa


revision = "j23a20260922"
down_revision = "i22a20260921"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "forensic_workers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("worker_reference", sa.String(24), nullable=False),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("token_digest", sa.String(64), nullable=False),
        sa.Column("allowed_tools_json", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_by_id", sa.Integer()),
        sa.Column("registered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
    )
    for column in ("worker_reference", "is_active", "created_by_id", "last_seen_at"):
        op.create_index(f"ix_forensic_workers_{column}", "forensic_workers", [column], unique=(column == "worker_reference"))
    op.create_table(
        "forensic_worker_jobs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("job_reference", sa.String(32), nullable=False),
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.Integer()),
        sa.Column("tool_id", sa.String(30), nullable=False),
        sa.Column("operation_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("claimed_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("error_summary", sa.Text()),
        sa.ForeignKeyConstraint(["run_id"], ["forensic_tool_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["worker_id"], ["forensic_workers.id"], ondelete="SET NULL"),
        sa.CheckConstraint("status IN ('Queued','Leased','Completed','Failed','Cancelled')", name="ck_forensic_worker_jobs_status"),
    )
    for column in ("job_reference", "run_id", "worker_id", "tool_id", "status", "source_sha256", "lease_expires_at"):
        op.create_index(f"ix_forensic_worker_jobs_{column}", "forensic_worker_jobs", [column], unique=(column in {"job_reference", "run_id"}))


def downgrade():
    op.drop_table("forensic_worker_jobs")
    op.drop_table("forensic_workers")
