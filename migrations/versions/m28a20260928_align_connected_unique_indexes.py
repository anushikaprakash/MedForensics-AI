"""Remove redundant connected-investigation indexes beside unique constraints."""

from alembic import op


revision = "m28a20260928"
down_revision = "m27a20260928"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_index("ix_connected_investigations_investigation_reference", table_name="connected_investigations")
    op.drop_index("ix_connected_investigations_case_id", table_name="connected_investigations")


def downgrade():
    op.create_index(
        "ix_connected_investigations_investigation_reference",
        "connected_investigations", ["investigation_reference"], unique=False,
    )
    op.create_index(
        "ix_connected_investigations_case_id",
        "connected_investigations", ["case_id"], unique=False,
    )
