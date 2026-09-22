"""Add indexes for final release list filters and ordering.

Revision ID: d12a20260812
Revises: c11a20260802
Create Date: 2026-08-12
"""

from alembic import op


revision = "d12a20260812"
down_revision = "c11a20260802"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index("ix_cases_status", "cases", ["status"], unique=False)
    op.create_index("ix_cases_priority", "cases", ["priority"], unique=False)
    op.create_index("ix_evidence_evidence_type", "evidence", ["evidence_type"], unique=False)
    op.create_index("ix_evidence_integrity_status", "evidence", ["integrity_status"], unique=False)
    op.create_index("ix_evidence_uploaded_at", "evidence", ["uploaded_at"], unique=False)


def downgrade():
    op.drop_index("ix_evidence_uploaded_at", table_name="evidence")
    op.drop_index("ix_evidence_integrity_status", table_name="evidence")
    op.drop_index("ix_evidence_evidence_type", table_name="evidence")
    op.drop_index("ix_cases_priority", table_name="cases")
    op.drop_index("ix_cases_status", table_name="cases")
