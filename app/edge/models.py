"""Minimal persistence for optional synthetic edge devices and sessions."""

from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db


def utc_now():
    return datetime.now(timezone.utc)


class EdgeSequence(db.Model):
    __tablename__ = "edge_sequences"
    kind: Mapped[str] = mapped_column(String(20), primary_key=True)
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class EdgeDevice(db.Model):
    __tablename__ = "edge_devices"
    __table_args__ = (
        CheckConstraint(
            "hardware_type IN ('Virtual Device','ESP32 Synthetic IoMT Device')",
            name="ck_edge_device_hardware_type",
        ),
        CheckConstraint("transport IN ('Virtual','USB Serial')", name="ck_edge_device_transport"),
        CheckConstraint(
            "status IN ('Provisioned','Connected','Idle','Offline','Revoked','Error')",
            name="ck_edge_device_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    edge_reference: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(160), nullable=False)
    device_type: Mapped[str] = mapped_column(String(80), nullable=False, default="Synthetic IoMT Telemetry Generator")
    hardware_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    transport: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    protocol_version: Mapped[str] = mapped_column(String(20), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    assigned_case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="RESTRICT"), nullable=False, index=True)
    digital_twin_device_id: Mapped[int | None] = mapped_column(ForeignKey("twin_medical_devices.id", ondelete="SET NULL"), index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Provisioned", index=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    last_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    firmware_label: Mapped[str | None] = mapped_column(String(80))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    assigned_case = relationship("Case")
    digital_twin_device = relationship("TwinMedicalDevice")
    creator = relationship("User")
    sessions: Mapped[list["EdgeSession"]] = relationship(
        back_populates="edge_device", cascade="all, delete-orphan",
        order_by="EdgeSession.created_at.desc()",
    )
    telemetry = relationship("TelemetryRecord", back_populates="edge_device")

    @property
    def validation_status(self) -> str:
        if self.hardware_type == "ESP32 Synthetic IoMT Device":
            return "Physical Hardware Validation: PENDING"
        return "Virtual Edge Validation: PASSED"


class EdgeSession(db.Model):
    __tablename__ = "edge_sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('Connected','Active','Completed','Disconnected','Failed')",
            name="ck_edge_session_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    session_reference: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    edge_device_id: Mapped[int] = mapped_column(ForeignKey("edge_devices.id", ondelete="CASCADE"), nullable=False, index=True)
    simulation_session_id: Mapped[int | None] = mapped_column(ForeignKey("simulation_sessions.id", ondelete="SET NULL"), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Connected", index=True)
    transport: Mapped[str] = mapped_column(String(30), nullable=False)
    events_received: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    events_accepted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    events_rejected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_events: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sequence_gap_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    protocol_version: Mapped[str] = mapped_column(String(20), nullable=False)
    gateway_version: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    edge_device: Mapped[EdgeDevice] = relationship(back_populates="sessions")
    simulation_session = relationship("SimulationSession")
    telemetry = relationship(
        "TelemetryRecord", back_populates="edge_session", cascade="all, delete-orphan",
        order_by="TelemetryRecord.sequence_number",
    )
    batches = relationship(
        "IngestionBatch", back_populates="edge_session", cascade="all, delete-orphan",
        order_by="IngestionBatch.batch_number",
    )
