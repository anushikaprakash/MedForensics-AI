"""Add truthful evidence provenance and RAW/DD forensic acquisition records."""

from alembic import op
import sqlalchemy as sa


revision = "m26a20260928"
down_revision = "l25a20260927"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("evidence") as batch:
        batch.add_column(sa.Column("detected_format", sa.String(80)))
        batch.add_column(sa.Column("collection_method", sa.String(160)))
        batch.add_column(sa.Column("collected_at", sa.DateTime(timezone=True)))
        batch.add_column(sa.Column("acquisition_information", sa.Text()))
        batch.add_column(sa.Column("provenance", sa.Text()))
        batch.add_column(sa.Column("compatible_tools_json", sa.Text(), nullable=False, server_default="[]"))
    with op.batch_alter_table("forensic_tool_runs") as batch:
        batch.add_column(sa.Column("result_category", sa.String(40), nullable=False, server_default="FORENSIC_TOOL_RESULT"))

    op.create_table(
        "forensic_acquisition_sequences",
        sa.Column("year", sa.Integer(), primary_key=True),
        sa.Column("last_number", sa.Integer(), nullable=False),
    )
    op.create_table(
        "forensic_acquisitions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("acquisition_reference", sa.String(19), nullable=False, unique=True),
        sa.Column("case_id", sa.Integer(), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("evidence_id", sa.Integer(), sa.ForeignKey("evidence.id", ondelete="RESTRICT"), unique=True),
        sa.Column("source_description", sa.String(300), nullable=False),
        sa.Column("source_type", sa.String(40), nullable=False),
        sa.Column("source_original_filename", sa.String(255), nullable=False),
        sa.Column("source_size", sa.Integer()),
        sa.Column("source_sha256", sa.String(64)),
        sa.Column("image_filename", sa.String(255)),
        sa.Column("image_format", sa.String(20), nullable=False, server_default="RAW/DD"),
        sa.Column("image_size", sa.Integer()),
        sa.Column("image_sha256", sa.String(64)),
        sa.Column("integrity_status", sa.String(20), nullable=False, server_default="Not Checked"),
        sa.Column("status", sa.String(30), nullable=False, server_default="PREPARED"),
        sa.Column("acquisition_method", sa.String(160), nullable=False),
        sa.Column("acquisition_tool", sa.String(120), nullable=False),
        sa.Column("operator_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("operator_snapshot", sa.String(120), nullable=False),
        sa.Column("authorization_confirmed", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text()),
        sa.Column("provenance", sa.Text()),
        sa.Column("error_summary", sa.Text()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "status IN ('PREPARED','READING SOURCE','WRITING IMAGE','HASHING','VERIFYING','COMPLETE','FAILED')",
            name="ck_forensic_acquisitions_status",
        ),
        sa.CheckConstraint("image_format IN ('RAW/DD')", name="ck_forensic_acquisitions_format"),
    )
    op.create_table(
        "forensic_acquisition_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("acquisition_id", sa.Integer(), sa.ForeignKey("forensic_acquisitions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("stage", sa.String(40), nullable=False),
        sa.Column("detail", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    for column in (
        "acquisition_reference", "case_id", "evidence_id", "source_sha256",
        "image_sha256", "integrity_status", "status", "operator_user_id", "started_at",
    ):
        op.create_index(f"ix_forensic_acquisitions_{column}", "forensic_acquisitions", [column])
    for column in ("acquisition_id", "created_at"):
        op.create_index(f"ix_forensic_acquisition_events_{column}", "forensic_acquisition_events", [column])


def downgrade():
    op.drop_table("forensic_acquisition_events")
    op.drop_table("forensic_acquisitions")
    op.drop_table("forensic_acquisition_sequences")
    with op.batch_alter_table("forensic_tool_runs") as batch:
        batch.drop_column("result_category")
    with op.batch_alter_table("evidence") as batch:
        for column in (
            "compatible_tools_json", "provenance", "acquisition_information",
            "collected_at", "collection_method", "detected_format",
        ):
            batch.drop_column(column)
