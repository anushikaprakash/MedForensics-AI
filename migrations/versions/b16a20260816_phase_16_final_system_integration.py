"""Phase 16 final system integration

Revision ID: b16a20260816
Revises: a15a20260812
Create Date: 2026-08-16
"""

from alembic import op
import sqlalchemy as sa


revision = "b16a20260816"
down_revision = "a15a20260812"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "cases", sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.false())
    )
    op.add_column("cases", sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("cases", sa.Column("archived_by", sa.String(length=120), nullable=True))
    op.create_index("ix_cases_is_archived", "cases", ["is_archived"], unique=False)
    op.create_index("ix_cases_archived_at", "cases", ["archived_at"], unique=False)

    op.create_table(
        "investigation_package_sequences",
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("last_number", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("year"),
    )
    op.create_table(
        "investigation_packages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("package_reference", sa.String(length=16), nullable=False),
        sa.Column("case_id", sa.Integer(), nullable=False),
        sa.Column("storage_filename", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("source_snapshot_hash", sa.String(length=64), nullable=False),
        sa.Column("integrity_status", sa.String(length=20), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("included_artifacts_json", sa.Text(), nullable=False),
        sa.Column("warning_summary", sa.Text(), nullable=True),
        sa.Column("generated_by_id", sa.Integer(), nullable=True),
        sa.Column("generated_by", sa.String(length=120), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('Completed','Completed With Warnings','Failed')",
            name="ck_investigation_packages_status",
        ),
        sa.CheckConstraint(
            "integrity_status IN ('Verified','Mismatch','Missing','Not Checked')",
            name="ck_investigation_packages_integrity",
        ),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["generated_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_filename"),
    )
    op.create_index(
        "ix_investigation_packages_package_reference",
        "investigation_packages", ["package_reference"], unique=True,
    )
    for name, columns in (
        ("ix_investigation_packages_case_id", ["case_id"]),
        ("ix_investigation_packages_status", ["status"]),
        ("ix_investigation_packages_source_snapshot_hash", ["source_snapshot_hash"]),
        ("ix_investigation_packages_integrity_status", ["integrity_status"]),
        ("ix_investigation_packages_generated_by_id", ["generated_by_id"]),
        ("ix_investigation_packages_generated_at", ["generated_at"]),
    ):
        op.create_index(name, "investigation_packages", columns, unique=False)


def downgrade():
    op.drop_table("investigation_packages")
    op.drop_table("investigation_package_sequences")
    op.drop_index("ix_cases_archived_at", table_name="cases")
    op.drop_index("ix_cases_is_archived", table_name="cases")
    with op.batch_alter_table("cases") as batch:
        batch.drop_column("archived_by")
        batch.drop_column("archived_at")
        batch.drop_column("is_archived")
