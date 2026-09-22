"""Add Phase 14 synthetic hospital digital twin.

Revision ID: f14a20260812
Revises: e13a20260812
Create Date: 2026-08-12
"""

from alembic import op
import sqlalchemy as sa


revision = "f14a20260812"
down_revision = "e13a20260812"
branch_labels = None
depends_on = None


def _indexes(table, definitions):
    for name, columns in definitions:
        op.create_index(name, table, columns, unique=False)


def upgrade():
    op.create_table(
        "digital_twin_sequences",
        sa.Column("kind", sa.String(20), primary_key=True),
        sa.Column("year", sa.Integer(), primary_key=True),
        sa.Column("last_number", sa.Integer(), nullable=False),
    )
    op.create_table(
        "digital_twin_hospitals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("twin_reference", sa.String(14), nullable=False, unique=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("simulation_seed", sa.Integer(), nullable=False),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_by", sa.String(120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('Offline','Ready','Running','Paused','Stopped','Error')", name="ck_twin_hospital_status"),
    )
    _indexes("digital_twin_hospitals", (("ix_digital_twin_hospitals_twin_reference", ["twin_reference"]), ("ix_digital_twin_hospitals_status", ["status"]), ("ix_digital_twin_hospitals_created_by_id", ["created_by_id"])))
    op.create_table(
        "twin_systems",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("hospital_id", sa.Integer(), sa.ForeignKey("digital_twin_hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("system_reference", sa.String(16), nullable=False, unique=True),
        sa.Column("system_type", sa.String(50), nullable=False), sa.Column("name", sa.String(160), nullable=False),
        sa.Column("hostname", sa.String(100), nullable=False), sa.Column("ip_address", sa.String(45), nullable=False),
        sa.Column("network_zone", sa.String(50), nullable=False), sa.Column("status", sa.String(20), nullable=False),
        sa.Column("criticality", sa.String(20), nullable=False), sa.Column("metadata_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    _indexes("twin_systems", (("ix_twin_systems_hospital_id", ["hospital_id"]), ("ix_twin_systems_system_reference", ["system_reference"]), ("ix_twin_systems_system_type", ["system_type"]), ("ix_twin_systems_network_zone", ["network_zone"]), ("ix_twin_systems_status", ["status"])))
    op.create_table(
        "twin_medical_devices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("hospital_id", sa.Integer(), sa.ForeignKey("digital_twin_hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("device_reference", sa.String(16), nullable=False, unique=True),
        sa.Column("device_type", sa.String(50), nullable=False), sa.Column("device_name", sa.String(160), nullable=False),
        sa.Column("device_id", sa.String(80), nullable=False, unique=True), sa.Column("ip_address", sa.String(45), nullable=False),
        sa.Column("network_zone", sa.String(50), nullable=False), sa.Column("firmware_version", sa.String(40), nullable=False),
        sa.Column("status", sa.String(20), nullable=False), sa.Column("criticality", sa.String(20), nullable=False),
        sa.Column("metadata_json", sa.Text(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    _indexes("twin_medical_devices", (("ix_twin_medical_devices_hospital_id", ["hospital_id"]), ("ix_twin_medical_devices_device_reference", ["device_reference"]), ("ix_twin_medical_devices_device_type", ["device_type"]), ("ix_twin_medical_devices_device_id", ["device_id"]), ("ix_twin_medical_devices_network_zone", ["network_zone"]), ("ix_twin_medical_devices_status", ["status"])))
    op.create_table(
        "simulation_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("session_reference", sa.String(16), nullable=False, unique=True),
        sa.Column("hospital_id", sa.Integer(), sa.ForeignKey("digital_twin_hospitals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("case_id", sa.Integer(), sa.ForeignKey("cases.id", ondelete="SET NULL")),
        sa.Column("parent_session_id", sa.Integer(), sa.ForeignKey("simulation_sessions.id", ondelete="SET NULL")),
        sa.Column("scenario_code", sa.String(30), nullable=False), sa.Column("scenario_version", sa.String(20), nullable=False),
        sa.Column("random_seed", sa.Integer(), nullable=False), sa.Column("speed_multiplier", sa.String(10), nullable=False),
        sa.Column("batch_size", sa.Integer(), nullable=False), sa.Column("auto_ingest", sa.Boolean(), nullable=False),
        sa.Column("auto_parse", sa.Boolean(), nullable=False), sa.Column("auto_timeline", sa.Boolean(), nullable=False),
        sa.Column("auto_detection", sa.Boolean(), nullable=False), sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("paused_at", sa.DateTime(timezone=True)), sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(20), nullable=False), sa.Column("current_simulated_time", sa.DateTime(timezone=True)),
        sa.Column("generated_event_count", sa.Integer(), nullable=False), sa.Column("ingested_event_count", sa.Integer(), nullable=False),
        sa.Column("error_count", sa.Integer(), nullable=False), sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_by", sa.String(120), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('Created','Running','Paused','Completed','Stopped','Failed')", name="ck_simulation_session_status"),
    )
    _indexes("simulation_sessions", (("ix_simulation_sessions_session_reference", ["session_reference"]), ("ix_simulation_sessions_hospital_id", ["hospital_id"]), ("ix_simulation_sessions_case_id", ["case_id"]), ("ix_simulation_sessions_parent_session_id", ["parent_session_id"]), ("ix_simulation_sessions_scenario_code", ["scenario_code"]), ("ix_simulation_sessions_status", ["status"]), ("ix_simulation_sessions_created_by_id", ["created_by_id"])))
    op.create_table(
        "simulation_ingestion_batches",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("session_id", sa.Integer(), sa.ForeignKey("simulation_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("batch_number", sa.Integer(), nullable=False), sa.Column("category_slug", sa.String(40), nullable=False),
        sa.Column("filename", sa.String(180), nullable=False), sa.Column("event_count", sa.Integer(), nullable=False),
        sa.Column("evidence_id", sa.Integer(), sa.ForeignKey("evidence.id", ondelete="SET NULL")),
        sa.Column("sha256_hash", sa.String(64)), sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("session_id", "batch_number", name="uq_simulation_batch_number"),
    )
    _indexes("simulation_ingestion_batches", (("ix_simulation_ingestion_batches_session_id", ["session_id"]), ("ix_simulation_ingestion_batches_evidence_id", ["evidence_id"]), ("ix_simulation_ingestion_batches_status", ["status"])))
    op.create_table(
        "telemetry_records",
        sa.Column("id", sa.Integer(), primary_key=True), sa.Column("session_id", sa.Integer(), sa.ForeignKey("simulation_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("batch_id", sa.Integer(), sa.ForeignKey("simulation_ingestion_batches.id", ondelete="SET NULL")),
        sa.Column("sequence_number", sa.Integer(), nullable=False), sa.Column("event_identifier", sa.String(80), nullable=False),
        sa.Column("source_type", sa.String(30), nullable=False), sa.Column("source_reference", sa.String(30), nullable=False),
        sa.Column("simulated_timestamp", sa.DateTime(timezone=True)), sa.Column("event_category", sa.String(40), nullable=False),
        sa.Column("event_action", sa.String(150), nullable=False), sa.Column("severity", sa.String(20), nullable=False),
        sa.Column("username", sa.String(150)), sa.Column("ip_address", sa.String(45)), sa.Column("hostname", sa.String(150)),
        sa.Column("device_id", sa.String(150)), sa.Column("message", sa.Text(), nullable=False), sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("ingestion_status", sa.String(20), nullable=False), sa.Column("evidence_id", sa.Integer(), sa.ForeignKey("evidence.id", ondelete="SET NULL")),
        sa.Column("normalized_event_id", sa.Integer(), sa.ForeignKey("normalized_events.id", ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("session_id", "event_identifier", name="uq_session_telemetry_identifier"),
        sa.CheckConstraint("ingestion_status IN ('Generated','Queued','Ingested','Rejected','Failed')", name="ck_telemetry_ingestion_status"),
    )
    _indexes("telemetry_records", (("ix_telemetry_records_session_id", ["session_id"]), ("ix_telemetry_records_batch_id", ["batch_id"]), ("ix_telemetry_records_source_type", ["source_type"]), ("ix_telemetry_records_source_reference", ["source_reference"]), ("ix_telemetry_records_simulated_timestamp", ["simulated_timestamp"]), ("ix_telemetry_records_event_category", ["event_category"]), ("ix_telemetry_records_severity", ["severity"]), ("ix_telemetry_records_ingestion_status", ["ingestion_status"]), ("ix_telemetry_records_evidence_id", ["evidence_id"]), ("ix_telemetry_records_normalized_event_id", ["normalized_event_id"])))


def downgrade():
    op.drop_table("telemetry_records")
    op.drop_table("simulation_ingestion_batches")
    op.drop_table("simulation_sessions")
    op.drop_table("twin_medical_devices")
    op.drop_table("twin_systems")
    op.drop_table("digital_twin_hospitals")
    op.drop_table("digital_twin_sequences")

