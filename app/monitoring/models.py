"""Durable provider, event-buffer, and incident-correlation records."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models import utc_now


class CollectorState(db.Model):
    __tablename__ = "monitoring_collectors"
    __table_args__ = (db.UniqueConstraint("provider_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="DISCONNECTED", index=True)
    cursor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    poll_requested: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_summary: Mapped[str | None] = mapped_column(Text)
    received_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    normalized_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)


class MonitoringEvent(db.Model):
    __tablename__ = "monitoring_events"
    __table_args__ = (db.UniqueConstraint("provider_id", "external_event_id", name="uq_monitoring_provider_event"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    external_event_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, index=True)
    event_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    source_type: Mapped[str | None] = mapped_column(String(40))
    source_system: Mapped[str | None] = mapped_column(String(150), index=True)
    identity: Mapped[str | None] = mapped_column(String(150), index=True)
    hostname: Mapped[str | None] = mapped_column(String(150))
    device_id: Mapped[str | None] = mapped_column(String(150))
    category: Mapped[str] = mapped_column(String(40), nullable=False, default="Other", index=True)
    action: Mapped[str | None] = mapped_column(String(150))
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="Unknown", index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    raw_payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    processing_state: Mapped[str] = mapped_column(String(24), nullable=False, default="Received", index=True)
    rule_state: Mapped[str] = mapped_column(String(24), nullable=False, default="Pending", index=True)
    mfai_state: Mapped[str] = mapped_column(String(24), nullable=False, default="Pending", index=True)
    error_summary: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    frozen: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    evidence_id: Mapped[int | None] = mapped_column(ForeignKey("evidence.id", ondelete="SET NULL"), index=True)
    normalized_event_id: Mapped[int | None] = mapped_column(ForeignKey("normalized_events.id", ondelete="SET NULL"), index=True)
    mfai_run_id: Mapped[int | None] = mapped_column(ForeignKey("mfai_analysis_runs.id", ondelete="SET NULL"), index=True)
    evidence = relationship("Evidence")
    normalized_event = relationship("NormalizedEvent")
    mfai_run = relationship("MFAIAnalysisRun")


class IncidentSequence(db.Model):
    __tablename__ = "incident_sequences"
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class IncidentCandidate(db.Model):
    __tablename__ = "incident_candidates"
    __table_args__ = (db.UniqueConstraint("incident_number"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_number: Mapped[str] = mapped_column(String(18), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="New", index=True)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    systems_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    mfai_classes_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    correlation_basis_json: Mapped[str] = mapped_column(Text, nullable=False)
    event_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    finding_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    evidence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    case_id: Mapped[int | None] = mapped_column(ForeignKey("cases.id", ondelete="SET NULL"), index=True)
    preserved_evidence_id: Mapped[int | None] = mapped_column(ForeignKey("evidence.id", ondelete="SET NULL"), index=True)
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    auto_created: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
    case = relationship("Case", foreign_keys=[case_id])
    preserved_evidence = relationship("Evidence", foreign_keys=[preserved_evidence_id])
    reviewer = relationship("User")
    event_links = relationship("IncidentEventLink", cascade="all, delete-orphan", order_by="IncidentEventLink.id")
    finding_links = relationship("IncidentFindingLink", cascade="all, delete-orphan")
    mfai_links = relationship("IncidentMFAILink", cascade="all, delete-orphan")


class IncidentEventLink(db.Model):
    __tablename__ = "incident_event_links"
    __table_args__ = (db.UniqueConstraint("incident_id", "monitoring_event_id", name="uq_incident_monitoring_event"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incident_candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    monitoring_event_id: Mapped[int] = mapped_column(ForeignKey("monitoring_events.id", ondelete="RESTRICT"), nullable=False, index=True)
    incident = relationship("IncidentCandidate", back_populates="event_links")
    monitoring_event = relationship("MonitoringEvent")


class IncidentFindingLink(db.Model):
    __tablename__ = "incident_finding_links"
    __table_args__ = (db.UniqueConstraint("incident_id", "finding_id", name="uq_incident_finding"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incident_candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    finding_id: Mapped[int] = mapped_column(ForeignKey("forensic_findings.id", ondelete="RESTRICT"), nullable=False, index=True)
    incident = relationship("IncidentCandidate", back_populates="finding_links")
    finding = relationship("ForensicFinding")


class IncidentMFAILink(db.Model):
    __tablename__ = "incident_mfai_links"
    __table_args__ = (db.UniqueConstraint("incident_id", "mfai_run_id", name="uq_incident_mfai"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incident_candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    mfai_run_id: Mapped[int] = mapped_column(ForeignKey("mfai_analysis_runs.id", ondelete="RESTRICT"), nullable=False, index=True)
    incident = relationship("IncidentCandidate", back_populates="mfai_links")
    mfai_run = relationship("MFAIAnalysisRun")
