"""Add Phase 15 optional synthetic edge-device lab.

Revision ID: a15a20260812
Revises: f14a20260812
Create Date: 2026-08-12
"""

from alembic import op
import sqlalchemy as sa


revision = "a15a20260812"
down_revision = "f14a20260812"
branch_labels = None
depends_on = None


def _indexes(table, definitions):
    for definition in definitions:
        name, columns, *unique = definition
        op.create_index(name, table, columns, unique=bool(unique and unique[0]))


PRIOR_UNIQUE_INDEXES = (
    ("digital_twin_hospitals", "ix_digital_twin_hospitals_twin_reference", ["twin_reference"]),
    ("research_experiment_runs", "ix_research_experiment_runs_case_id", ["case_id"]),
    ("research_experiment_runs", "ix_research_experiment_runs_run_reference", ["run_reference"]),
    ("research_experiments", "ix_research_experiments_experiment_reference", ["experiment_reference"]),
    ("simulation_sessions", "ix_simulation_sessions_session_reference", ["session_reference"]),
    ("synthetic_scenarios", "ix_synthetic_scenarios_scenario_code", ["scenario_code"]),
    ("twin_medical_devices", "ix_twin_medical_devices_device_id", ["device_id"]),
    ("twin_medical_devices", "ix_twin_medical_devices_device_reference", ["device_reference"]),
    ("twin_systems", "ix_twin_systems_system_reference", ["system_reference"]),
)


def upgrade():
    op.create_table(
        "edge_sequences",
        sa.Column("kind", sa.String(20), primary_key=True),
        sa.Column("year", sa.Integer(), primary_key=True),
        sa.Column("last_number", sa.Integer(), nullable=False),
    )
    op.create_table(
        "edge_devices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("edge_reference", sa.String(20), nullable=False, unique=True),
        sa.Column("display_name", sa.String(160), nullable=False),
        sa.Column("device_type", sa.String(80), nullable=False),
        sa.Column("hardware_type", sa.String(50), nullable=False),
        sa.Column("transport", sa.String(30), nullable=False),
        sa.Column("protocol_version", sa.String(20), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("assigned_case_id", sa.Integer(), sa.ForeignKey("cases.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("digital_twin_device_id", sa.Integer(), sa.ForeignKey("twin_medical_devices.id", ondelete="SET NULL")),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True)),
        sa.Column("last_sequence", sa.Integer(), nullable=False),
        sa.Column("firmware_label", sa.String(80)),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_by", sa.String(120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("hardware_type IN ('Virtual Device','ESP32 Synthetic IoMT Device')", name="ck_edge_device_hardware_type"),
        sa.CheckConstraint("transport IN ('Virtual','USB Serial')", name="ck_edge_device_transport"),
        sa.CheckConstraint("status IN ('Provisioned','Connected','Idle','Offline','Revoked','Error')", name="ck_edge_device_status"),
    )
    _indexes("edge_devices", (
        ("ix_edge_devices_edge_reference", ["edge_reference"], True),
        ("ix_edge_devices_hardware_type", ["hardware_type"]),
        ("ix_edge_devices_transport", ["transport"]),
        ("ix_edge_devices_assigned_case_id", ["assigned_case_id"]),
        ("ix_edge_devices_digital_twin_device_id", ["digital_twin_device_id"]),
        ("ix_edge_devices_status", ["status"]),
        ("ix_edge_devices_is_enabled", ["is_enabled"]),
        ("ix_edge_devices_last_seen_at", ["last_seen_at"]),
        ("ix_edge_devices_created_by_id", ["created_by_id"]),
    ))
    op.create_table(
        "edge_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("session_reference", sa.String(24), nullable=False, unique=True),
        sa.Column("edge_device_id", sa.Integer(), sa.ForeignKey("edge_devices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("simulation_session_id", sa.Integer(), sa.ForeignKey("simulation_sessions.id", ondelete="SET NULL")),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("transport", sa.String(30), nullable=False),
        sa.Column("events_received", sa.Integer(), nullable=False),
        sa.Column("events_accepted", sa.Integer(), nullable=False),
        sa.Column("events_rejected", sa.Integer(), nullable=False),
        sa.Column("duplicate_events", sa.Integer(), nullable=False),
        sa.Column("sequence_gap_count", sa.Integer(), nullable=False),
        sa.Column("last_sequence", sa.Integer(), nullable=False),
        sa.Column("protocol_version", sa.String(20), nullable=False),
        sa.Column("gateway_version", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('Connected','Active','Completed','Disconnected','Failed')", name="ck_edge_session_status"),
    )
    _indexes("edge_sessions", (
        ("ix_edge_sessions_session_reference", ["session_reference"], True),
        ("ix_edge_sessions_edge_device_id", ["edge_device_id"]),
        ("ix_edge_sessions_simulation_session_id", ["simulation_session_id"]),
        ("ix_edge_sessions_status", ["status"]),
    ))

    with op.batch_alter_table("simulation_ingestion_batches", recreate="always") as batch:
        batch.alter_column("session_id", existing_type=sa.Integer(), nullable=True)
        batch.add_column(sa.Column("edge_session_id", sa.Integer()))
        batch.create_foreign_key("fk_simulation_ingestion_batches_edge_session_id", "edge_sessions", ["edge_session_id"], ["id"], ondelete="CASCADE")
        batch.create_unique_constraint("uq_edge_batch_number", ["edge_session_id", "batch_number"])
        batch.create_check_constraint(
            "ck_ingestion_batch_single_origin",
            "(session_id IS NOT NULL AND edge_session_id IS NULL) OR (session_id IS NULL AND edge_session_id IS NOT NULL)",
        )
        batch.create_index("ix_simulation_ingestion_batches_edge_session_id", ["edge_session_id"])

    with op.batch_alter_table("telemetry_records", recreate="always") as batch:
        batch.alter_column("session_id", existing_type=sa.Integer(), nullable=True)
        batch.add_column(sa.Column("edge_device_id", sa.Integer()))
        batch.add_column(sa.Column("edge_session_id", sa.Integer()))
        batch.add_column(sa.Column("edge_sequence", sa.Integer()))
        batch.add_column(sa.Column("gateway_received_at", sa.DateTime(timezone=True)))
        batch.add_column(sa.Column("device_uptime_ms", sa.Integer()))
        batch.add_column(sa.Column("time_source", sa.String(30)))
        batch.add_column(sa.Column("protocol_version", sa.String(20)))
        batch.create_foreign_key("fk_telemetry_records_edge_device_id", "edge_devices", ["edge_device_id"], ["id"], ondelete="CASCADE")
        batch.create_foreign_key("fk_telemetry_records_edge_session_id", "edge_sessions", ["edge_session_id"], ["id"], ondelete="CASCADE")
        batch.create_unique_constraint("uq_edge_telemetry_identifier", ["edge_session_id", "event_identifier"])
        batch.create_check_constraint(
            "ck_telemetry_single_origin",
            "(session_id IS NOT NULL AND edge_session_id IS NULL) OR (session_id IS NULL AND edge_session_id IS NOT NULL)",
        )
        batch.create_index("ix_telemetry_records_edge_device_id", ["edge_device_id"])
        batch.create_index("ix_telemetry_records_edge_session_id", ["edge_session_id"])
        batch.create_index("ix_telemetry_records_gateway_received_at", ["gateway_received_at"])

    # Normalize previously separate non-unique indexes whose mapped columns are
    # declared unique. The unique constraints already exist; this aligns the
    # explicitly named indexes with SQLAlchemy metadata for a drift-free head.
    for table, name, columns in PRIOR_UNIQUE_INDEXES:
        op.drop_index(name, table_name=table)
        op.create_index(name, table, columns, unique=True)


def downgrade():
    for table, name, columns in PRIOR_UNIQUE_INDEXES:
        op.drop_index(name, table_name=table)
        op.create_index(name, table, columns, unique=False)
    op.execute("DELETE FROM telemetry_records WHERE edge_session_id IS NOT NULL")
    op.execute("DELETE FROM simulation_ingestion_batches WHERE edge_session_id IS NOT NULL")
    with op.batch_alter_table("telemetry_records", recreate="always") as batch:
        batch.drop_index("ix_telemetry_records_gateway_received_at")
        batch.drop_index("ix_telemetry_records_edge_session_id")
        batch.drop_index("ix_telemetry_records_edge_device_id")
        batch.drop_constraint("ck_telemetry_single_origin", type_="check")
        batch.drop_constraint("uq_edge_telemetry_identifier", type_="unique")
        batch.drop_constraint("fk_telemetry_records_edge_session_id", type_="foreignkey")
        batch.drop_constraint("fk_telemetry_records_edge_device_id", type_="foreignkey")
        for name in ("protocol_version", "time_source", "device_uptime_ms", "gateway_received_at", "edge_sequence", "edge_session_id", "edge_device_id"):
            batch.drop_column(name)
        batch.alter_column("session_id", existing_type=sa.Integer(), nullable=False)
    with op.batch_alter_table("simulation_ingestion_batches", recreate="always") as batch:
        batch.drop_index("ix_simulation_ingestion_batches_edge_session_id")
        batch.drop_constraint("ck_ingestion_batch_single_origin", type_="check")
        batch.drop_constraint("uq_edge_batch_number", type_="unique")
        batch.drop_constraint("fk_simulation_ingestion_batches_edge_session_id", type_="foreignkey")
        batch.drop_column("edge_session_id")
        batch.alter_column("session_id", existing_type=sa.Integer(), nullable=False)
    op.drop_table("edge_sessions")
    op.drop_table("edge_devices")
    op.drop_table("edge_sequences")
