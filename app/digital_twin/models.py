"""Persistence for the cybersecurity-only synthetic hospital digital twin."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, event, inspect
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db


def utc_now():
    return datetime.now(timezone.utc)


class DigitalTwinSequence(db.Model):
    __tablename__ = "digital_twin_sequences"
    kind: Mapped[str] = mapped_column(String(20), primary_key=True)
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class DigitalTwinHospital(db.Model):
    __tablename__ = "digital_twin_hospitals"
    __table_args__ = (CheckConstraint("status IN ('Offline','Ready','Running','Paused','Stopped','Error')", name="ck_twin_hospital_status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    twin_reference: Mapped[str] = mapped_column(String(14), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Ready", index=True)
    simulation_seed: Mapped[int] = mapped_column(Integer, nullable=False, default=42)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    creator = relationship("User")
    systems: Mapped[list["TwinSystem"]] = relationship(back_populates="hospital", cascade="all, delete-orphan", order_by="TwinSystem.system_reference")
    devices: Mapped[list["TwinMedicalDevice"]] = relationship(back_populates="hospital", cascade="all, delete-orphan", order_by="TwinMedicalDevice.device_reference")
    sessions: Mapped[list["SimulationSession"]] = relationship(back_populates="hospital", cascade="all, delete-orphan", order_by="SimulationSession.created_at.desc()")


class TwinSystem(db.Model):
    __tablename__ = "twin_systems"
    id: Mapped[int] = mapped_column(primary_key=True)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("digital_twin_hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    system_reference: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    system_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    hostname: Mapped[str] = mapped_column(String(100), nullable=False)
    ip_address: Mapped[str] = mapped_column(String(45), nullable=False)
    network_zone: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Online", index=True)
    criticality: Mapped[str] = mapped_column(String(20), nullable=False, default="High")
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    hospital: Mapped[DigitalTwinHospital] = relationship(back_populates="systems")


class TwinMedicalDevice(db.Model):
    __tablename__ = "twin_medical_devices"
    id: Mapped[int] = mapped_column(primary_key=True)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("digital_twin_hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    device_reference: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    device_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    device_name: Mapped[str] = mapped_column(String(160), nullable=False)
    device_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    ip_address: Mapped[str] = mapped_column(String(45), nullable=False)
    network_zone: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    firmware_version: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Online", index=True)
    criticality: Mapped[str] = mapped_column(String(20), nullable=False, default="High")
    metadata_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    hospital: Mapped[DigitalTwinHospital] = relationship(back_populates="devices")


class SimulationSession(db.Model):
    __tablename__ = "simulation_sessions"
    __table_args__ = (CheckConstraint("status IN ('Created','Running','Paused','Completed','Stopped','Failed')", name="ck_simulation_session_status"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    session_reference: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    hospital_id: Mapped[int] = mapped_column(ForeignKey("digital_twin_hospitals.id", ondelete="CASCADE"), nullable=False, index=True)
    case_id: Mapped[int | None] = mapped_column(ForeignKey("cases.id", ondelete="SET NULL"), index=True)
    parent_session_id: Mapped[int | None] = mapped_column(ForeignKey("simulation_sessions.id", ondelete="SET NULL"), index=True)
    scenario_code: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    scenario_version: Mapped[str] = mapped_column(String(20), nullable=False, default="1.0")
    random_seed: Mapped[int] = mapped_column(Integer, nullable=False)
    speed_multiplier: Mapped[str] = mapped_column(String(10), nullable=False, default="Instant")
    batch_size: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    auto_ingest: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    auto_parse: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    auto_timeline: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    auto_detection: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Created", index=True)
    current_simulated_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    generated_event_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ingested_event_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    # Phase 4 normal-run provenance. Nullable fields preserve legacy scenario sessions.
    run_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="Scenario", index=True)
    configuration_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    simulation_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    requested_duration_seconds: Mapped[int | None] = mapped_column(Integer)
    event_volume: Mapped[str | None] = mapped_column(String(10))
    generator_version: Mapped[str | None] = mapped_column(String(40))
    domain_version: Mapped[str | None] = mapped_column(String(20))
    domain_fingerprint: Mapped[str | None] = mapped_column(String(64), index=True)
    reproducibility_fingerprint: Mapped[str | None] = mapped_column(String(64), index=True)
    event_stream_digest: Mapped[str | None] = mapped_column(String(64))
    failure_summary: Mapped[str | None] = mapped_column(Text)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    hospital: Mapped[DigitalTwinHospital] = relationship(back_populates="sessions")
    case = relationship("Case")
    creator = relationship("User", foreign_keys=[created_by_id])
    parent_session: Mapped["SimulationSession | None"] = relationship(remote_side="SimulationSession.id")
    telemetry: Mapped[list["TelemetryRecord"]] = relationship(back_populates="session", cascade="all, delete-orphan", order_by="TelemetryRecord.sequence_number")
    batches: Mapped[list["IngestionBatch"]] = relationship(back_populates="session", cascade="all, delete-orphan", order_by="IngestionBatch.batch_number")
    artifact_imports: Mapped[list["EvidenceArtifactImport"]] = relationship(
        back_populates="session", cascade="all, delete-orphan",
        order_by="EvidenceArtifactImport.imported_at",
    )
    ground_truth_manifest: Mapped["GroundTruthManifest | None"] = relationship(
        back_populates="session", cascade="all, delete-orphan", uselist=False,
    )


class GroundTruthManifest(db.Model):
    """Protected control-plane truth; never part of telemetry/evidence serialization."""

    __tablename__ = "ground_truth_manifests"
    __table_args__ = (
        CheckConstraint("status IN ('DRAFT','FINALIZED')", name="ck_ground_truth_manifest_status"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    manifest_reference: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    simulation_session_id: Mapped[int] = mapped_column(
        ForeignKey("simulation_sessions.id", ondelete="CASCADE"), unique=True,
        nullable=False, index=True,
    )
    schema_version: Mapped[str] = mapped_column(String(20), nullable=False)
    scenario_id: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    scenario_version: Mapped[str] = mapped_column(String(20), nullable=False)
    generator_version: Mapped[str] = mapped_column(String(40), nullable=False)
    domain_version: Mapped[str] = mapped_column(String(20), nullable=False)
    truth_json: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="DRAFT", index=True)
    integrity_sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    session: Mapped[SimulationSession] = relationship(back_populates="ground_truth_manifest")


class EvidenceArtifactImport(db.Model):
    """Safe provenance link from preserved evidence to a generated artifact."""

    __tablename__ = "digital_twin_artifact_imports"
    __table_args__ = (
        db.UniqueConstraint("case_id", "artifact_id", "artifact_sha256", name="uq_case_artifact_import"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    simulation_session_id: Mapped[int] = mapped_column(
        ForeignKey("simulation_sessions.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="RESTRICT"), nullable=False, index=True)
    evidence_id: Mapped[int] = mapped_column(
        ForeignKey("evidence.id", ondelete="CASCADE"), unique=True, nullable=False, index=True,
    )
    artifact_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    artifact_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    generated_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    source_category: Mapped[str] = mapped_column(String(40), nullable=False)
    imported_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    session: Mapped[SimulationSession] = relationship(back_populates="artifact_imports")
    case = relationship("Case")
    evidence = relationship("Evidence")
    imported_by = relationship("User")


@event.listens_for(GroundTruthManifest, "before_update")
def _protect_finalized_manifest(_mapper, _connection, target):
    state = inspect(target)
    original = state.attrs.status.history.deleted
    was_finalized = bool(original and original[0] == "FINALIZED") or (
        target.status == "FINALIZED" and not state.attrs.status.history.has_changes()
    )
    protected = ("truth_json", "schema_version", "scenario_id", "scenario_version",
                 "generator_version", "domain_version", "simulation_session_id",
                 "integrity_sha256")
    if was_finalized and any(state.attrs[name].history.has_changes() for name in protected):
        raise ValueError("A finalized ground-truth manifest is immutable.")


class IngestionBatch(db.Model):
    __tablename__ = "simulation_ingestion_batches"
    __table_args__ = (
        db.UniqueConstraint("session_id", "batch_number", name="uq_simulation_batch_number"),
        db.UniqueConstraint("edge_session_id", "batch_number", name="uq_edge_batch_number"),
        CheckConstraint(
            "(session_id IS NOT NULL AND edge_session_id IS NULL) OR "
            "(session_id IS NULL AND edge_session_id IS NOT NULL)",
            name="ck_ingestion_batch_single_origin",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int | None] = mapped_column(ForeignKey("simulation_sessions.id", ondelete="CASCADE"), index=True)
    edge_session_id: Mapped[int | None] = mapped_column(ForeignKey("edge_sessions.id", ondelete="CASCADE"), index=True)
    batch_number: Mapped[int] = mapped_column(Integer, nullable=False)
    category_slug: Mapped[str] = mapped_column(String(40), nullable=False)
    filename: Mapped[str] = mapped_column(String(180), nullable=False)
    event_count: Mapped[int] = mapped_column(Integer, nullable=False)
    evidence_id: Mapped[int | None] = mapped_column(ForeignKey("evidence.id", ondelete="SET NULL"), index=True)
    sha256_hash: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Queued", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    session: Mapped[SimulationSession | None] = relationship(back_populates="batches")
    edge_session = relationship("EdgeSession", back_populates="batches")
    evidence = relationship("Evidence")


class TelemetryRecord(db.Model):
    __tablename__ = "telemetry_records"
    __table_args__ = (
        db.UniqueConstraint("session_id", "event_identifier", name="uq_session_telemetry_identifier"),
        db.UniqueConstraint("edge_session_id", "event_identifier", name="uq_edge_telemetry_identifier"),
        CheckConstraint(
            "(session_id IS NOT NULL AND edge_session_id IS NULL) OR "
            "(session_id IS NULL AND edge_session_id IS NOT NULL)",
            name="ck_telemetry_single_origin",
        ),
        CheckConstraint("ingestion_status IN ('Generated','Queued','Ingested','Rejected','Failed')", name="ck_telemetry_ingestion_status"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int | None] = mapped_column(ForeignKey("simulation_sessions.id", ondelete="CASCADE"), index=True)
    edge_device_id: Mapped[int | None] = mapped_column(ForeignKey("edge_devices.id", ondelete="CASCADE"), index=True)
    edge_session_id: Mapped[int | None] = mapped_column(ForeignKey("edge_sessions.id", ondelete="CASCADE"), index=True)
    edge_sequence: Mapped[int | None] = mapped_column(Integer)
    batch_id: Mapped[int | None] = mapped_column(ForeignKey("simulation_ingestion_batches.id", ondelete="SET NULL"), index=True)
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    event_identifier: Mapped[str] = mapped_column(String(80), nullable=False)
    source_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    source_reference: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    simulated_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    gateway_received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    device_uptime_ms: Mapped[int | None] = mapped_column(Integer)
    time_source: Mapped[str | None] = mapped_column(String(30))
    protocol_version: Mapped[str | None] = mapped_column(String(20))
    event_category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    event_action: Mapped[str] = mapped_column(String(150), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    username: Mapped[str | None] = mapped_column(String(150))
    ip_address: Mapped[str | None] = mapped_column(String(45))
    hostname: Mapped[str | None] = mapped_column(String(150))
    device_id: Mapped[str | None] = mapped_column(String(150))
    message: Mapped[str] = mapped_column(Text, nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    ingestion_status: Mapped[str] = mapped_column(String(20), nullable=False, default="Generated", index=True)
    evidence_id: Mapped[int | None] = mapped_column(ForeignKey("evidence.id", ondelete="SET NULL"), index=True)
    normalized_event_id: Mapped[int | None] = mapped_column(ForeignKey("normalized_events.id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    session: Mapped[SimulationSession | None] = relationship(back_populates="telemetry")
    edge_device = relationship("EdgeDevice", back_populates="telemetry")
    edge_session = relationship("EdgeSession", back_populates="telemetry")
    batch = relationship("IngestionBatch")
    evidence = relationship("Evidence")
    normalized_event = relationship("NormalizedEvent")
