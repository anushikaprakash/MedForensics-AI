"""Create Phase 3 case-management tables.

Revision ID: f158f367e52a
Revises:
Create Date: 2026-08-01 18:38:54.556541

This migration intentionally leaves tables owned by the preserved legacy
prototype untouched.
"""

from alembic import op
import sqlalchemy as sa


revision = "f158f367e52a"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "case_number_sequences",
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("last_number", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("year"),
    )
    op.create_table(
        "cases",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("case_number", sa.String(length=12), nullable=False),
        sa.Column("title", sa.String(length=150), nullable=False),
        sa.Column("hospital_name", sa.String(length=150), nullable=False),
        sa.Column("incident_type", sa.String(length=40), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("priority", sa.String(length=20), nullable=False),
        sa.Column("investigator_name", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "priority IN ('Low', 'Medium', 'High', 'Critical')",
            name="ck_cases_priority",
        ),
        sa.CheckConstraint(
            "status IN ('Open', 'Under Investigation', 'On Hold', 'Resolved', 'Closed')",
            name="ck_cases_status",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_cases_case_number"), ["case_number"], unique=True
        )


def downgrade():
    with op.batch_alter_table("cases", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_cases_case_number"))
    op.drop_table("cases")
    op.drop_table("case_number_sequences")
