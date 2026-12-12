"""Remove redundant non-unique acquisition indexes beside unique constraints."""

from alembic import op


revision = "m27a20260928"
down_revision = "m26a20260928"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_index("ix_forensic_acquisitions_acquisition_reference", table_name="forensic_acquisitions")
    op.drop_index("ix_forensic_acquisitions_evidence_id", table_name="forensic_acquisitions")


def downgrade():
    op.create_index(
        "ix_forensic_acquisitions_acquisition_reference",
        "forensic_acquisitions", ["acquisition_reference"], unique=False,
    )
    op.create_index(
        "ix_forensic_acquisitions_evidence_id",
        "forensic_acquisitions", ["evidence_id"], unique=False,
    )
