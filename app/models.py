"""Database models for cases, evidence, parsing runs, and normalized events."""

from datetime import datetime, timezone

from flask_login import UserMixin
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


INCIDENT_TYPES = (
    "Ransomware",
    "Unauthorized Access",
    "Data Breach",
    "Medical Device Tampering",
    "Insider Threat",
    "Malware Infection",
    "Network Intrusion",
    "Other",
)
CASE_STATUSES = ("Open", "Under Investigation", "On Hold", "Resolved", "Closed")
CASE_PRIORITIES = ("Low", "Medium", "High", "Critical")
EVIDENCE_TYPES = (
    "Structured Log / Audit Evidence",
    "Network Capture Evidence",
    "Memory Evidence",
    "Disk / Logical Forensic Image",
    "Suspicious File / Malware Sample",
    "Metadata-Bearing Evidence",
    "General File Evidence",
    "Medical Device Log",
    "EHR Access Log",
    "Hospital Server Log",
    "Network Log",
    "Firewall Log",
    "Authentication Log",
    "Incident Note",
    "Disk Image",
    "Memory Image",
    "Packet Capture",
    "Media or Document",
    "Other",
)
INTEGRITY_STATUSES = ("Verified", "Mismatch", "Missing", "Not Checked")
EVIDENCE_AUDIT_ACTIONS = (
    "Uploaded",
    "Viewed",
    "Downloaded",
    "Integrity Verified",
    "Metadata Updated",
    "Deleted",
    "Parsing Started",
    "Parsing Completed",
    "Parsing Failed",
    "Parsing Re-run",
)
EVENT_SEVERITIES = ("Informational", "Low", "Medium", "High", "Critical", "Unknown")
EVENT_CATEGORIES = (
    "Authentication", "Network", "File Activity", "Medical Device", "EHR Access",
    "System", "Malware", "Configuration Change", "Other",
)
PARSING_RUN_STATUSES = ("Running", "Completed", "Completed With Warnings", "Failed")
TIMELINE_RUN_STATUSES = PARSING_RUN_STATUSES
TIMESTAMP_STATUSES = ("Confirmed", "No Timezone", "Estimated", "Missing")
TIMELINE_IMPORTANCE = ("Normal", "Important", "Critical")
FINDING_STATUSES = ("New", "Under Review", "Accepted", "Dismissed", "Needs More Evidence")
FINDING_SEVERITIES = ("Low", "Medium", "High", "Critical")
FINDING_CATEGORIES = ("Authentication", "Ransomware", "EHR Access", "Medical Device", "Network", "System Availability", "Data Access", "Other")
FINDING_RELATIONSHIPS = ("Trigger Event", "Supporting Event", "Context Event", "Follow-up Event")
USER_ROLES = ("Administrator", "Investigator", "Reviewer", "Auditor")
CASE_ACCESS_LEVELS = ("Owner", "Contributor", "Reviewer", "Viewer")


def utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    """Authenticated application identity. Password material is never serialized."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('Administrator', 'Investigator', 'Reviewer', 'Auditor')",
            name="ck_users_role",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str | None] = mapped_column(String(254), unique=True, nullable=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    password_changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notify_case_updates: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_evidence_analysis: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_team_activity: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notify_system_alerts: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    session_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    created_by: Mapped["User | None"] = relationship(
        remote_side="User.id", foreign_keys=[created_by_id]
    )
    assignments: Mapped[list["CaseAssignment"]] = relationship(
        back_populates="user", passive_deletes=True, foreign_keys="CaseAssignment.user_id"
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password, method="scrypt")
        self.password_changed_at = utc_now()

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def is_locked(self) -> bool:
        if self.locked_until is None:
            return False
        value = self.locked_until
        now = utc_now()
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value > now

    def safe_profile(self) -> dict:
        return {
            "id": self.id,
            "username": self.username,
            "display_name": self.display_name,
            "email": self.email,
            "role": self.role,
            "is_active": self.is_active,
        }

    def __repr__(self) -> str:
        return f"<User {self.username} ({self.role})>"


class Case(db.Model):
    """A healthcare digital-forensic investigation case."""

    __tablename__ = "cases"
    __table_args__ = (
        CheckConstraint(
            "status IN ('Open', 'Under Investigation', 'On Hold', 'Resolved', 'Closed')",
            name="ck_cases_status",
        ),
        CheckConstraint(
            "priority IN ('Low', 'Medium', 'High', 'Critical')",
            name="ck_cases_priority",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    case_number: Mapped[str] = mapped_column(String(12), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    hospital_name: Mapped[str] = mapped_column(String(150), nullable=False)
    incident_type: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="Open", index=True)
    priority: Mapped[str] = mapped_column(String(20), nullable=False, default="Medium", index=True)
    investigator_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_research_case: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, index=True
    )
    origin: Mapped[str] = mapped_column(String(30), nullable=False, default="Manual", index=True)
    # Application-validated nullable reference. A physical FK would create a
    # three-table DDL cycle with evidence preservation on SQLite.
    source_incident_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    is_archived: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, index=True
    )
    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    archived_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )
    evidence_items: Mapped[list["Evidence"]] = relationship(
        back_populates="case",
        passive_deletes=True,
        order_by="Evidence.uploaded_at.desc()",
    )
    normalized_events: Mapped[list["NormalizedEvent"]] = relationship(
        back_populates="case", passive_deletes=True
    )
    timeline_runs: Mapped[list["TimelineRun"]] = relationship(
        back_populates="case", passive_deletes=True,
        order_by="TimelineRun.started_at.desc()",
    )
    detection_runs: Mapped[list["DetectionRun"]] = relationship(
        back_populates="case", passive_deletes=True,
        order_by="DetectionRun.started_at.desc()",
    )
    assignments: Mapped[list["CaseAssignment"]] = relationship(
        back_populates="case", passive_deletes=True, order_by="CaseAssignment.assigned_at.desc()"
    )
    investigation_packages: Mapped[list["InvestigationPackage"]] = relationship(
        back_populates="case", passive_deletes=True,
        order_by="InvestigationPackage.generated_at.desc()",
    )
    connected_investigation: Mapped["ConnectedInvestigation | None"] = relationship(
        back_populates="case", passive_deletes=True, uselist=False,
    )

    def __repr__(self) -> str:
        return f"<Case {self.case_number}: {self.title}>"


class CaseAssignment(db.Model):
    """Server-enforced case access assignment with a retained inactive state."""

    __tablename__ = "case_assignments"
    __table_args__ = (
        db.UniqueConstraint("case_id", "user_id", name="uq_case_assignment_user"),
        CheckConstraint(
            "access_level IN ('Owner', 'Contributor', 'Reviewer', 'Viewer')",
            name="ck_case_assignments_access_level",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[int] = mapped_column(
        ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    access_level: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    assigned_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)

    case: Mapped[Case] = relationship(back_populates="assignments")
    user: Mapped[User] = relationship(back_populates="assignments", foreign_keys=[user_id])
    assigned_by: Mapped[User | None] = relationship(foreign_keys=[assigned_by_id])


class ConnectedInvestigationSequence(db.Model):
    """Durable yearly sequence for the presentation-facing investigation ID."""

    __tablename__ = "connected_investigation_sequences"
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class ConnectedInvestigation(db.Model):
    """Authorized application target and persisted orchestration state.

    This record never grants access to a target.  It records the investigator's
    authorization attestation and, for connector mode, the allowlisted connector
    result used by the existing evidence pipeline.
    """

    __tablename__ = "connected_investigations"
    __table_args__ = (
        CheckConstraint(
            "connection_type IN ('CONNECTED_APPLICATION','URL_ONLY_LIMITED')",
            name="ck_connected_investigations_connection_type",
        ),
        CheckConstraint(
            "connection_status IN ('NOT_CHECKED','CONNECTED','LIMITED','FAILED')",
            name="ck_connected_investigations_connection_status",
        ),
        CheckConstraint(
            "analysis_status IN ('NOT_STARTED','RUNNING','COMPLETED','COMPLETED_WITH_WARNINGS','FAILED')",
            name="ck_connected_investigations_analysis_status",
        ),
        CheckConstraint(
            "human_review_state IN ('PENDING','SUPPORTED','NOT_SUPPORTED','INCONCLUSIVE')",
            name="ck_connected_investigations_human_review",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    investigation_reference: Mapped[str] = mapped_column(String(18), unique=True, nullable=False)
    case_id: Mapped[int] = mapped_column(
        ForeignKey("cases.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    application_name: Mapped[str] = mapped_column(String(150), nullable=False)
    application_url: Mapped[str] = mapped_column(String(500), nullable=False)
    connection_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    connection_status: Mapped[str] = mapped_column(String(20), nullable=False, default="NOT_CHECKED", index=True)
    connector_provider: Mapped[str | None] = mapped_column(String(80))
    connector_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    authorization_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    authorization_confirmed_by: Mapped[str] = mapped_column(String(120), nullable=False)
    authorization_confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    analysis_status: Mapped[str] = mapped_column(String(40), nullable=False, default="NOT_STARTED", index=True)
    analysis_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    analysis_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_run_reference: Mapped[str | None] = mapped_column(String(40), index=True)
    package_import_id: Mapped[int | None] = mapped_column(
        ForeignKey("meridian_package_imports.id", ondelete="SET NULL"), index=True
    )
    tool_status_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    combined_summary_json: Mapped[str | None] = mapped_column(Text)
    assessment_text: Mapped[str | None] = mapped_column(Text)
    human_review_state: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING", index=True)
    human_review_note: Mapped[str | None] = mapped_column(Text)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    reviewer_snapshot: Mapped[str | None] = mapped_column(String(120))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    report_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("report_generation_runs.id", ondelete="SET NULL"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    case: Mapped[Case] = relationship(back_populates="connected_investigation")
    package_import: Mapped["MeridianPackageImport | None"] = relationship(foreign_keys=[package_import_id])
    reviewer: Mapped[User | None] = relationship(foreign_keys=[reviewed_by_user_id])
    report_run: Mapped["ReportGenerationRun | None"] = relationship(foreign_keys=[report_run_id])


class SecurityAuditSequence(db.Model):
    __tablename__ = "security_audit_sequences"
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class SecurityAuditLog(db.Model):
    """Append-only security and high-value forensic action record."""

    __tablename__ = "security_audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_reference: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    username_snapshot: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    outcome: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    case_id: Mapped[int | None] = mapped_column(
        ForeignKey("cases.id", ondelete="SET NULL"), nullable=True, index=True
    )
    target_type: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    target_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    target_reference: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True, index=True)
    user_agent_summary: Mapped[str | None] = mapped_column(String(200), nullable=True)
    request_method: Mapped[str | None] = mapped_column(String(10), nullable=True)
    request_path: Mapped[str | None] = mapped_column(String(300), nullable=True)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, index=True)

    user: Mapped[User | None] = relationship()
    case: Mapped[Case | None] = relationship()


class BackupSequence(db.Model):
    __tablename__ = "backup_sequences"
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class CaseNumberSequence(db.Model):
    """Durable yearly counter used to issue non-reusable case numbers."""

    __tablename__ = "case_number_sequences"

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class Evidence(db.Model):
    """An immutable uploaded file and its investigator-managed metadata."""

    __tablename__ = "evidence"
    __table_args__ = (
        CheckConstraint(
            "integrity_status IN ('Verified', 'Mismatch', 'Missing', 'Not Checked')",
            name="ck_evidence_integrity_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    evidence_number: Mapped[str] = mapped_column(
        String(12), unique=True, nullable=False, index=True
    )
    case_id: Mapped[int] = mapped_column(
        ForeignKey("cases.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    file_extension: Mapped[str] = mapped_column(String(10), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    source_system: Mapped[str | None] = mapped_column(String(150), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    uploaded_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )
    integrity_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="Verified", index=True
    )
    is_original: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_format: Mapped[str | None] = mapped_column(String(80), nullable=True)
    collection_method: Mapped[str | None] = mapped_column(String(160), nullable=True)
    collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    acquisition_information: Mapped[str | None] = mapped_column(Text, nullable=True)
    provenance: Mapped[str | None] = mapped_column(Text, nullable=True)
    compatible_tools_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")

    case: Mapped[Case] = relationship(back_populates="evidence_items")
    audit_logs: Mapped[list["EvidenceAuditLog"]] = relationship(
        back_populates="evidence",
        passive_deletes=True,
        order_by="EvidenceAuditLog.timestamp.desc()",
    )
    normalized_events: Mapped[list["NormalizedEvent"]] = relationship(
        back_populates="evidence", passive_deletes=True
    )
    parsing_runs: Mapped[list["ParsingRun"]] = relationship(
        back_populates="evidence", passive_deletes=True,
        order_by="ParsingRun.started_at.desc()",
    )

    def __repr__(self) -> str:
        return f"<Evidence {self.evidence_number}: {self.original_filename}>"


class EvidenceNumberSequence(db.Model):
    """Durable yearly counter for non-reusable evidence numbers."""

    __tablename__ = "evidence_number_sequences"

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class EvidenceAuditLog(db.Model):
    """Append-only evidence action history retained after evidence deletion."""

    __tablename__ = "evidence_audit_logs"
    __table_args__ = (
        CheckConstraint(
            "action IN ('Uploaded', 'Viewed', 'Downloaded', 'Integrity Verified', "
            "'Metadata Updated', 'Deleted', 'Parsing Started', 'Parsing Completed', "
            "'Parsing Failed', 'Parsing Re-run')",
            name="ck_evidence_audit_action",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    evidence_id: Mapped[int | None] = mapped_column(
        ForeignKey("evidence.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(30), nullable=False)
    actor: Mapped[str] = mapped_column(String(120), nullable=False)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    evidence: Mapped[Evidence | None] = relationship(back_populates="audit_logs")

    def __repr__(self) -> str:
        return f"<EvidenceAuditLog {self.action} at {self.timestamp.isoformat()}>"


class EventNumberSequence(db.Model):
    __tablename__ = "event_number_sequences"
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class NormalizedEvent(db.Model):
    """A deterministic extraction linked to its case and source evidence."""

    __tablename__ = "normalized_events"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('Informational', 'Low', 'Medium', 'High', 'Critical', 'Unknown')",
            name="ck_normalized_events_severity",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    event_number: Mapped[str] = mapped_column(String(14), unique=True, nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidence.id", ondelete="CASCADE"), nullable=False, index=True)
    event_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    source_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    source_system: Mapped[str | None] = mapped_column(String(150), nullable=True, index=True)
    event_category: Mapped[str] = mapped_column(String(40), nullable=False, default="Other", index=True)
    event_action: Mapped[str | None] = mapped_column(String(150), nullable=True)
    actor: Mapped[str | None] = mapped_column(String(150), nullable=True)
    username: Mapped[str | None] = mapped_column(String(150), nullable=True, index=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True, index=True)
    device_id: Mapped[str | None] = mapped_column(String(150), nullable=True, index=True)
    hostname: Mapped[str | None] = mapped_column(String(150), nullable=True, index=True)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="Unknown", index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    raw_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    parser_name: Mapped[str] = mapped_column(String(80), nullable=False)
    parser_version: Mapped[str] = mapped_column(String(20), nullable=False)
    parsing_status: Mapped[str] = mapped_column(String(30), nullable=False, default="Parsed")
    confidence: Mapped[float] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    case: Mapped[Case] = relationship(back_populates="normalized_events")
    evidence: Mapped[Evidence] = relationship(back_populates="normalized_events")
    timeline_entries: Mapped[list["TimelineEntry"]] = relationship(
        back_populates="normalized_event", passive_deletes=True
    )
    finding_links: Mapped[list["FindingEventLink"]] = relationship(
        back_populates="normalized_event", passive_deletes=True
    )


class ParsingRun(db.Model):
    """Statistics and safe error summary for one parsing attempt."""

    __tablename__ = "parsing_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('Running', 'Completed', 'Completed With Warnings', 'Failed')",
            name="ck_parsing_runs_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidence.id", ondelete="CASCADE"), nullable=False, index=True)
    parser_name: Mapped[str] = mapped_column(String(80), nullable=False)
    parser_version: Mapped[str] = mapped_column(String(20), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="Running")
    total_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    parsed_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warning_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    evidence: Mapped[Evidence] = relationship(back_populates="parsing_runs")


class TimelineRunSequence(db.Model):
    """Durable yearly counter for non-reusable timeline references."""

    __tablename__ = "timeline_run_sequences"
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class TimelineRun(db.Model):
    """One deterministic reconstruction attempt for a case."""

    __tablename__ = "timeline_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('Running', 'Completed', 'Completed With Warnings', 'Failed')",
            name="ck_timeline_runs_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_reference: Mapped[str] = mapped_column(String(12), unique=True, nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="Running")
    total_events: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    timestamped_events: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    untimestamped_events: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    grouped_events: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warning_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warning_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False, default="Local Investigator")
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)

    case: Mapped[Case] = relationship(back_populates="timeline_runs")
    entries: Mapped[list["TimelineEntry"]] = relationship(
        back_populates="timeline_run", passive_deletes=True,
        order_by="TimelineEntry.sequence_number",
    )


class TimelineEntry(db.Model):
    """A source-linked event position within one timeline reconstruction."""

    __tablename__ = "timeline_entries"
    __table_args__ = (
        CheckConstraint(
            "timestamp_status IN ('Confirmed', 'No Timezone', 'Estimated', 'Missing')",
            name="ck_timeline_entries_timestamp_status",
        ),
        CheckConstraint(
            "importance IN ('Normal', 'Important', 'Critical')",
            name="ck_timeline_entries_importance",
        ),
        db.UniqueConstraint("timeline_run_id", "normalized_event_id", name="uq_timeline_entry_run_event"),
        db.UniqueConstraint("timeline_run_id", "sequence_number", name="uq_timeline_entry_run_sequence"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    timeline_run_id: Mapped[int] = mapped_column(ForeignKey("timeline_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    normalized_event_id: Mapped[int] = mapped_column(ForeignKey("normalized_events.id", ondelete="RESTRICT"), nullable=False, index=True)
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    displayed_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    timestamp_status: Mapped[str] = mapped_column(String(20), nullable=False)
    event_group: Mapped[str] = mapped_column(String(50), nullable=False, default="Other")
    event_label: Mapped[str] = mapped_column(String(160), nullable=False)
    related_event_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    importance: Mapped[str] = mapped_column(String(20), nullable=False, default="Normal", index=True)
    investigator_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_bookmarked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    timeline_run: Mapped[TimelineRun] = relationship(back_populates="entries")
    normalized_event: Mapped[NormalizedEvent] = relationship(back_populates="timeline_entries")
    case: Mapped[Case] = relationship()


class DetectionRunSequence(db.Model):
    __tablename__ = "detection_run_sequences"
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class FindingNumberSequence(db.Model):
    __tablename__ = "finding_number_sequences"
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class DetectionRun(db.Model):
    __tablename__ = "detection_runs"
    __table_args__ = (CheckConstraint("status IN ('Running','Completed','Completed With Warnings','Failed')", name="ck_detection_runs_status"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    run_reference: Mapped[str] = mapped_column(String(12), unique=True, nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="Running")
    total_rules: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rules_triggered: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    findings_created: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    events_analyzed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warning_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warning_summary: Mapped[str | None] = mapped_column(Text)
    error_summary: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False, default="Local Investigator")
    engine_version: Mapped[str] = mapped_column(String(20), nullable=False, default="1.0")
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    case: Mapped[Case] = relationship(back_populates="detection_runs")
    findings: Mapped[list["ForensicFinding"]] = relationship(back_populates="detection_run", passive_deletes=True)


class ForensicFinding(db.Model):
    __tablename__ = "forensic_findings"
    __table_args__ = (
        CheckConstraint("status IN ('New','Under Review','Accepted','Dismissed','Needs More Evidence')", name="ck_findings_status"),
        CheckConstraint("severity IN ('Low','Medium','High','Critical')", name="ck_findings_severity"),
        db.UniqueConstraint("detection_run_id", "fingerprint", name="uq_finding_run_fingerprint"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    finding_number: Mapped[str] = mapped_column(String(14), unique=True, nullable=False, index=True)
    detection_run_id: Mapped[int] = mapped_column(ForeignKey("detection_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_id: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    rule_name: Mapped[str] = mapped_column(String(160), nullable=False)
    rule_version: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    confidence: Mapped[float] = mapped_column(nullable=False)
    confidence_basis: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    trigger_conditions: Mapped[str] = mapped_column(Text, nullable=False)
    observed_values: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    first_event_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    last_event_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    event_count: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="New", index=True)
    investigator_note: Mapped[str | None] = mapped_column(Text)
    investigator_conclusion: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[str | None] = mapped_column(String(120))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_bookmarked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
    detection_run: Mapped[DetectionRun] = relationship(back_populates="findings")
    case: Mapped[Case] = relationship()
    event_links: Mapped[list["FindingEventLink"]] = relationship(back_populates="finding", passive_deletes=True)


class FindingEventLink(db.Model):
    __tablename__ = "finding_event_links"
    __table_args__ = (db.UniqueConstraint("finding_id", "normalized_event_id", name="uq_finding_event_link"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    finding_id: Mapped[int] = mapped_column(ForeignKey("forensic_findings.id", ondelete="CASCADE"), nullable=False, index=True)
    normalized_event_id: Mapped[int] = mapped_column(ForeignKey("normalized_events.id", ondelete="RESTRICT"), nullable=False, index=True)
    relationship: Mapped[str] = mapped_column(String(30), nullable=False, default="Supporting Event")
    contribution: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    finding: Mapped[ForensicFinding] = db.relationship(back_populates="event_links")
    normalized_event: Mapped[NormalizedEvent] = db.relationship(back_populates="finding_links")


class AIAnalysisRunSequence(db.Model):
    __tablename__="ai_analysis_run_sequences"
    year: Mapped[int]=mapped_column(Integer,primary_key=True); last_number: Mapped[int]=mapped_column(Integer,nullable=False)

class AIAnalysisRun(db.Model):
    __tablename__="ai_analysis_runs"
    id: Mapped[int]=mapped_column(primary_key=True)
    run_reference: Mapped[str]=mapped_column(String(12),unique=True,nullable=False,index=True)
    case_id: Mapped[int]=mapped_column(ForeignKey("cases.id",ondelete="CASCADE"),nullable=False,index=True)
    finding_id: Mapped[int|None]=mapped_column(ForeignKey("forensic_findings.id",ondelete="SET NULL"),index=True)
    task_type: Mapped[str]=mapped_column(String(40),nullable=False,index=True)
    provider_name: Mapped[str]=mapped_column(String(50),nullable=False); model_name: Mapped[str]=mapped_column(String(100),nullable=False); prompt_version: Mapped[str]=mapped_column(String(50),nullable=False)
    source_snapshot_hash: Mapped[str]=mapped_column(String(64),nullable=False,index=True); question: Mapped[str|None]=mapped_column(String(500))
    started_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utc_now,nullable=False); completed_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True)); status: Mapped[str]=mapped_column(String(40),nullable=False,default="Running",index=True)
    response_id: Mapped[str|None]=mapped_column(String(120)); input_tokens: Mapped[int|None]=mapped_column(Integer); output_tokens: Mapped[int|None]=mapped_column(Integer); total_tokens: Mapped[int|None]=mapped_column(Integer); latency_ms: Mapped[int|None]=mapped_column(Integer)
    warning_count: Mapped[int]=mapped_column(Integer,default=0,nullable=False); error_count: Mapped[int]=mapped_column(Integer,default=0,nullable=False); warning_summary: Mapped[str|None]=mapped_column(Text); error_summary: Mapped[str|None]=mapped_column(Text); created_by: Mapped[str]=mapped_column(String(120),default="Local Investigator",nullable=False); created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utc_now,nullable=False)
    case: Mapped[Case]=relationship(); finding: Mapped["ForensicFinding|None"]=relationship(); insights: Mapped[list["AIInsight"]]=relationship(back_populates="analysis_run",passive_deletes=True)

    @property
    def provenance_label(self):
        if "fake" in (self.provider_name or "").lower() or "test" in (self.model_name or "").lower():
            return "Synthetic/test output — not a live provider result"
        return "Stored provider output — not live monitoring"

class AIInsight(db.Model):
    __tablename__="ai_insights"
    id: Mapped[int]=mapped_column(primary_key=True); ai_analysis_run_id: Mapped[int]=mapped_column(ForeignKey("ai_analysis_runs.id",ondelete="CASCADE"),nullable=False,index=True); insight_type: Mapped[str]=mapped_column(String(40),nullable=False); title: Mapped[str]=mapped_column(String(200),nullable=False); summary: Mapped[str]=mapped_column(Text,nullable=False); detailed_analysis: Mapped[str|None]=mapped_column(Text); evidence_gaps: Mapped[str|None]=mapped_column(Text); recommended_next_steps: Mapped[str|None]=mapped_column(Text); suggested_questions: Mapped[str|None]=mapped_column(Text); limitations: Mapped[str|None]=mapped_column(Text); answer_text: Mapped[str|None]=mapped_column(Text); grounding_status: Mapped[str]=mapped_column(String(30),nullable=False,index=True); created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utc_now,nullable=False)
    analysis_run: Mapped[AIAnalysisRun]=relationship(back_populates="insights"); references: Mapped[list["AIReferenceLink"]]=relationship(back_populates="insight",passive_deletes=True)

class AIReferenceLink(db.Model):
    __tablename__="ai_reference_links"
    id: Mapped[int]=mapped_column(primary_key=True); ai_insight_id: Mapped[int]=mapped_column(ForeignKey("ai_insights.id",ondelete="CASCADE"),nullable=False,index=True); reference_type: Mapped[str]=mapped_column(String(30),nullable=False); reference_id: Mapped[int]=mapped_column(Integer,nullable=False); reference_label: Mapped[str]=mapped_column(String(30),nullable=False,index=True); support_role: Mapped[str]=mapped_column(String(30),nullable=False,default="Direct Support"); quoted_fact: Mapped[str|None]=mapped_column(Text); created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utc_now,nullable=False)
    insight: Mapped[AIInsight]=relationship(back_populates="references")


class MFAIAnalysisRunSequence(db.Model):
    """Durable annual counter for local MFAI analysis receipts."""

    __tablename__ = "mfai_analysis_run_sequences"
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class MFAIAnalysisRun(db.Model):
    """Persistent, reviewable output from the frozen local MFAI-Core model."""

    __tablename__ = "mfai_analysis_runs"
    __table_args__ = (
        db.UniqueConstraint("run_reference", name="uq_mfai_run_reference"),
        db.UniqueConstraint(
            "normalized_event_id", "model_hash", "context_snapshot_hash", "reanalysis_number",
            name="uq_mfai_event_model_context_revision",
        ),
        CheckConstraint(
            "status IN ('Completed','Failed')", name="ck_mfai_analysis_status"
        ),
        CheckConstraint(
            "review_state IN ('UNREVIEWED','SUPPORTED','NOT_SUPPORTED','INCONCLUSIVE')",
            name="ck_mfai_review_state",
        ),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    run_reference: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    normalized_event_id: Mapped[int] = mapped_column(ForeignKey("normalized_events.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidence.id", ondelete="RESTRICT"), nullable=False, index=True)
    supersedes_run_id: Mapped[int | None] = mapped_column(ForeignKey("mfai_analysis_runs.id", ondelete="SET NULL"), index=True)
    reanalysis_number: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    model_name: Mapped[str] = mapped_column(String(40), nullable=False, default="MFAI-Core")
    model_version: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    model_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    feature_contract_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    preprocessing_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    calibration_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    context_cutoff: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    context_snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    context_event_count: Mapped[int] = mapped_column(Integer, nullable=False)
    predicted_class: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    class_scores_json: Mapped[str] = mapped_column(Text, nullable=False)
    calibrated_confidence: Mapped[float] = mapped_column(nullable=False)
    confidence_flag: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    explanation_json: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Completed", index=True)
    error_summary: Mapped[str | None] = mapped_column(Text)
    operator_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    operator_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    review_state: Mapped[str] = mapped_column(String(20), nullable=False, default="UNREVIEWED", index=True)
    review_note: Mapped[str | None] = mapped_column(Text)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    reviewer_snapshot: Mapped[str | None] = mapped_column(String(120))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, index=True)

    case: Mapped["Case"] = relationship()
    normalized_event: Mapped["NormalizedEvent"] = relationship()
    evidence: Mapped["Evidence"] = relationship()
    operator: Mapped["User | None"] = relationship(foreign_keys=[operator_user_id])
    reviewer: Mapped["User | None"] = relationship(foreign_keys=[reviewed_by_user_id])
    supersedes: Mapped["MFAIAnalysisRun | None"] = relationship(remote_side=[id], foreign_keys=[supersedes_run_id])


class MFAISequenceRunSequence(db.Model):
    """Durable annual counter for MFAI-Core v4 sequence receipts."""

    __tablename__ = "mfai_sequence_run_sequences"
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class MFAISequenceRun(db.Model):
    """Persisted, reviewable research output for one correlated event sequence."""

    __tablename__ = "mfai_sequence_runs"
    __table_args__ = (
        db.UniqueConstraint("run_reference", name="uq_mfai_sequence_run_reference"),
        db.UniqueConstraint(
            "case_id", "model_hash", "context_fingerprint",
            name="uq_mfai_sequence_case_model_context",
        ),
        CheckConstraint(
            "status IN ('Completed','Failed')", name="ck_mfai_sequence_status"
        ),
        CheckConstraint(
            "review_state IN ('UNREVIEWED','SUPPORTED','NOT_SUPPORTED','INCONCLUSIVE')",
            name="ck_mfai_sequence_review_state",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_reference: Mapped[str] = mapped_column(String(18), unique=True, nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    model_version: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    model_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    context_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    sequence_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    sequence_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    event_count: Mapped[int] = mapped_column(Integer, nullable=False)
    event_ids_json: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_ids_json: Mapped[str] = mapped_column(Text, nullable=False)
    entities_json: Mapped[str] = mapped_column(Text, nullable=False)
    predicted_class: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    class_scores_json: Mapped[str] = mapped_column(Text, nullable=False)
    attack_chain_probability: Mapped[float] = mapped_column(nullable=False)
    correlation_state: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    important_transitions_json: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(nullable=False)
    review_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Completed", index=True)
    error_summary: Mapped[str | None] = mapped_column(Text)
    operator_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    operator_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    review_state: Mapped[str] = mapped_column(String(20), nullable=False, default="UNREVIEWED", index=True)
    review_note: Mapped[str | None] = mapped_column(Text)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    reviewer_snapshot: Mapped[str | None] = mapped_column(String(120))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, index=True)

    case: Mapped["Case"] = relationship()
    operator: Mapped["User | None"] = relationship(foreign_keys=[operator_user_id])
    reviewer: Mapped["User | None"] = relationship(foreign_keys=[reviewed_by_user_id])
    event_links: Mapped[list["MFAISequenceEventLink"]] = relationship(
        back_populates="run", cascade="all, delete-orphan",
        order_by="MFAISequenceEventLink.sequence_position",
    )


class MFAISequenceEventLink(db.Model):
    """Per-event sequence membership with stable normalized-event provenance."""

    __tablename__ = "mfai_sequence_event_links"
    __table_args__ = (
        db.UniqueConstraint("run_id", "normalized_event_id", name="uq_mfai_sequence_run_event"),
        db.UniqueConstraint("run_id", "sequence_position", name="uq_mfai_sequence_run_position"),
        CheckConstraint(
            "membership_state IN ('NO','UNCERTAIN','YES')",
            name="ck_mfai_sequence_membership_state",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("mfai_sequence_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    normalized_event_id: Mapped[int] = mapped_column(ForeignKey("normalized_events.id", ondelete="RESTRICT"), nullable=False, index=True)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidence.id", ondelete="RESTRICT"), nullable=False, index=True)
    sequence_position: Mapped[int] = mapped_column(Integer, nullable=False)
    membership_probability: Mapped[float] = mapped_column(nullable=False)
    membership_state: Mapped[str] = mapped_column(String(12), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    run: Mapped[MFAISequenceRun] = relationship(back_populates="event_links")
    normalized_event: Mapped["NormalizedEvent"] = relationship()
    evidence: Mapped["Evidence"] = relationship()


class ClaimNumberSequence(db.Model):
    __tablename__ = "claim_number_sequences"
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class VerificationRunSequence(db.Model):
    __tablename__ = "verification_run_sequences"
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class Claim(db.Model):
    __tablename__ = "claims"
    id: Mapped[int] = mapped_column(primary_key=True)
    claim_number: Mapped[str] = mapped_column(String(14), unique=True, nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    claim_text: Mapped[str] = mapped_column(String(1000), nullable=False)
    normalized_claim_text: Mapped[str] = mapped_column(String(1000), nullable=False)
    claim_type: Mapped[str] = mapped_column(String(40), nullable=False, default="General", index=True)
    submitted_by: Mapped[str] = mapped_column(String(120), nullable=False, default="Local Investigator")
    claim_source: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="Ready for Verification", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
    case: Mapped[Case] = relationship()
    elements: Mapped[list["ClaimElement"]] = relationship(back_populates="claim", cascade="all, delete-orphan", order_by="ClaimElement.id")
    verification_runs: Mapped[list["VerificationRun"]] = relationship(back_populates="claim", cascade="all, delete-orphan", order_by="VerificationRun.created_at.desc()")


class ClaimElement(db.Model):
    __tablename__ = "claim_elements"
    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, index=True)
    element_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    element_value: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_value: Mapped[str] = mapped_column(String(255), nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    extraction_method: Mapped[str] = mapped_column(String(40), nullable=False, default="Deterministic")
    element_result: Mapped[str] = mapped_column(String(30), nullable=False, default="Missing")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    claim: Mapped[Claim] = relationship(back_populates="elements")


class VerificationRun(db.Model):
    __tablename__ = "verification_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_reference: Mapped[str] = mapped_column(String(14), unique=True, nullable=False, index=True)
    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    engine_version: Mapped[str] = mapped_column(String(20), nullable=False, default="1.0")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="Running", index=True)
    system_result: Mapped[str | None] = mapped_column(String(30), index=True)
    overall_confidence: Mapped[float] = mapped_column(nullable=False, default=0.0)
    support_score: Mapped[float] = mapped_column(nullable=False, default=0.0)
    contradiction_score: Mapped[float] = mapped_column(nullable=False, default=0.0)
    completeness_score: Mapped[float] = mapped_column(nullable=False, default=0.0)
    temporal_score: Mapped[float] = mapped_column(nullable=False, default=0.0)
    identity_score: Mapped[float] = mapped_column(nullable=False, default=0.0)
    source_diversity_score: Mapped[float] = mapped_column(nullable=False, default=0.0)
    result_summary: Mapped[str | None] = mapped_column(Text)
    result_explanation: Mapped[str | None] = mapped_column(Text)
    evidence_gaps: Mapped[str | None] = mapped_column(Text)
    limitations: Mapped[str | None] = mapped_column(Text)
    source_snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    total_records_reviewed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    supporting_record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    contradictory_record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    context_record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warning_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    warning_summary: Mapped[str | None] = mapped_column(Text)
    error_summary: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(String(120), nullable=False, default="Local Investigator")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    claim: Mapped[Claim] = relationship(back_populates="verification_runs")
    case: Mapped[Case] = relationship()
    record_links: Mapped[list["VerificationRecordLink"]] = relationship(back_populates="verification_run", cascade="all, delete-orphan", order_by="VerificationRecordLink.id")
    reviews: Mapped[list["InvestigatorVerificationReview"]] = relationship(back_populates="verification_run", cascade="all, delete-orphan", order_by="InvestigatorVerificationReview.created_at.desc()")


class VerificationRecordLink(db.Model):
    __tablename__ = "verification_record_links"
    id: Mapped[int] = mapped_column(primary_key=True)
    verification_run_id: Mapped[int] = mapped_column(ForeignKey("verification_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    reference_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    reference_id: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_label: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    relationship: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    match_score: Mapped[float] = mapped_column(nullable=False, default=0.0)
    match_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    manually_added: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    added_by: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    verification_run: Mapped[VerificationRun] = db.relationship(back_populates="record_links")


class InvestigatorVerificationReview(db.Model):
    __tablename__ = "investigator_verification_reviews"
    id: Mapped[int] = mapped_column(primary_key=True)
    verification_run_id: Mapped[int] = mapped_column(ForeignKey("verification_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    investigator_decision: Mapped[str] = mapped_column(String(40), nullable=False, default="Not Reviewed", index=True)
    reviewed_by: Mapped[str] = mapped_column(String(120), nullable=False)
    review_note: Mapped[str | None] = mapped_column(Text)
    final_conclusion: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
    verification_run: Mapped[VerificationRun] = relationship(back_populates="reviews")


class ReportRunSequence(db.Model):
    __tablename__="report_run_sequences"
    year: Mapped[int]=mapped_column(Integer,primary_key=True);last_number: Mapped[int]=mapped_column(Integer,nullable=False)

class ReportConfiguration(db.Model):
    __tablename__="report_configurations"
    id: Mapped[int]=mapped_column(primary_key=True);case_id: Mapped[int]=mapped_column(ForeignKey("cases.id",ondelete="CASCADE"),nullable=False,index=True)
    report_title: Mapped[str]=mapped_column(String(200),nullable=False);report_type: Mapped[str]=mapped_column(String(60),nullable=False,index=True);purpose: Mapped[str|None]=mapped_column(String(1000));prepared_for: Mapped[str|None]=mapped_column(String(200));prepared_by: Mapped[str|None]=mapped_column(String(200));organization_name: Mapped[str|None]=mapped_column(String(200))
    include_executive_summary: Mapped[bool]=mapped_column(Boolean,default=True,nullable=False);include_case_information: Mapped[bool]=mapped_column(Boolean,default=True,nullable=False);include_evidence_inventory: Mapped[bool]=mapped_column(Boolean,default=True,nullable=False);include_chain_of_custody: Mapped[bool]=mapped_column(Boolean,default=True,nullable=False);include_event_summary: Mapped[bool]=mapped_column(Boolean,default=True,nullable=False);include_timeline: Mapped[bool]=mapped_column(Boolean,default=True,nullable=False);include_findings: Mapped[bool]=mapped_column(Boolean,default=True,nullable=False);include_claim_verification: Mapped[bool]=mapped_column(Boolean,default=True,nullable=False);include_investigator_notes: Mapped[bool]=mapped_column(Boolean,default=True,nullable=False);include_ai_assistance: Mapped[bool]=mapped_column(Boolean,default=False,nullable=False);include_mfai_assistance: Mapped[bool]=mapped_column(Boolean,default=False,nullable=False);include_evidence_gaps: Mapped[bool]=mapped_column(Boolean,default=True,nullable=False);include_recommendations: Mapped[bool]=mapped_column(Boolean,default=True,nullable=False);include_appendices: Mapped[bool]=mapped_column(Boolean,default=True,nullable=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utc_now,nullable=False);updated_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utc_now,onupdate=utc_now,nullable=False);case: Mapped[Case]=relationship();runs: Mapped[list["ReportGenerationRun"]]=relationship(back_populates="configuration",cascade="all, delete-orphan")

class ReportGenerationRun(db.Model):
    __tablename__="report_generation_runs";__table_args__=(db.UniqueConstraint("case_id","report_version",name="uq_report_case_version"),)
    id: Mapped[int]=mapped_column(primary_key=True);run_reference: Mapped[str]=mapped_column(String(14),unique=True,nullable=False,index=True);case_id: Mapped[int]=mapped_column(ForeignKey("cases.id",ondelete="CASCADE"),nullable=False,index=True);configuration_id: Mapped[int]=mapped_column(ForeignKey("report_configurations.id",ondelete="CASCADE"),nullable=False,index=True);report_version: Mapped[int]=mapped_column(Integer,nullable=False);report_title: Mapped[str]=mapped_column(String(200),nullable=False);report_type: Mapped[str]=mapped_column(String(60),nullable=False);status: Mapped[str]=mapped_column(String(30),default="Running",nullable=False,index=True)
    started_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utc_now,nullable=False);completed_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True));html_filename: Mapped[str|None]=mapped_column(String(30));pdf_filename: Mapped[str|None]=mapped_column(String(30));json_filename: Mapped[str|None]=mapped_column(String(30));manifest_filename: Mapped[str|None]=mapped_column(String(40));pdf_sha256_hash: Mapped[str|None]=mapped_column(String(64));html_sha256_hash: Mapped[str|None]=mapped_column(String(64));source_snapshot_hash: Mapped[str]=mapped_column(String(64),nullable=False,index=True);pdf_integrity_status: Mapped[str]=mapped_column(String(20),default="Not Checked",nullable=False);pdf_verified_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True));total_pages: Mapped[int]=mapped_column(Integer,default=0,nullable=False);evidence_count: Mapped[int]=mapped_column(Integer,default=0,nullable=False);event_count: Mapped[int]=mapped_column(Integer,default=0,nullable=False);timeline_entry_count: Mapped[int]=mapped_column(Integer,default=0,nullable=False);finding_count: Mapped[int]=mapped_column(Integer,default=0,nullable=False);claim_count: Mapped[int]=mapped_column(Integer,default=0,nullable=False);ai_section_count: Mapped[int]=mapped_column(Integer,default=0,nullable=False);warning_count: Mapped[int]=mapped_column(Integer,default=0,nullable=False);error_count: Mapped[int]=mapped_column(Integer,default=0,nullable=False);warning_summary: Mapped[str|None]=mapped_column(Text);error_summary: Mapped[str|None]=mapped_column(Text);generated_by: Mapped[str]=mapped_column(String(200),nullable=False);created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utc_now,nullable=False)
    case: Mapped[Case]=relationship();configuration: Mapped[ReportConfiguration]=relationship(back_populates="runs");sections: Mapped[list["ReportSectionRecord"]]=relationship(back_populates="report_run",cascade="all, delete-orphan",order_by="ReportSectionRecord.section_order");references: Mapped[list["ReportReferenceLink"]]=relationship(back_populates="report_run",cascade="all, delete-orphan")

class ReportSectionRecord(db.Model):
    __tablename__="report_section_records";id: Mapped[int]=mapped_column(primary_key=True);report_run_id: Mapped[int]=mapped_column(ForeignKey("report_generation_runs.id",ondelete="CASCADE"),nullable=False,index=True);section_key: Mapped[str]=mapped_column(String(50),nullable=False);section_title: Mapped[str]=mapped_column(String(100),nullable=False);section_order: Mapped[int]=mapped_column(Integer,nullable=False);status: Mapped[str]=mapped_column(String(30),nullable=False);record_count: Mapped[int]=mapped_column(Integer,default=0,nullable=False);warning_count: Mapped[int]=mapped_column(Integer,default=0,nullable=False);warning_summary: Mapped[str|None]=mapped_column(Text);source_references: Mapped[str|None]=mapped_column(Text);created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utc_now,nullable=False);report_run: Mapped[ReportGenerationRun]=relationship(back_populates="sections")

class ReportReferenceLink(db.Model):
    __tablename__="report_reference_links";id: Mapped[int]=mapped_column(primary_key=True);report_run_id: Mapped[int]=mapped_column(ForeignKey("report_generation_runs.id",ondelete="CASCADE"),nullable=False,index=True);report_section_id: Mapped[int|None]=mapped_column(ForeignKey("report_section_records.id",ondelete="CASCADE"),index=True);reference_type: Mapped[str]=mapped_column(String(30),nullable=False,index=True);reference_id: Mapped[int]=mapped_column(Integer,nullable=False);reference_label: Mapped[str]=mapped_column(String(30),nullable=False,index=True);relationship: Mapped[str]=mapped_column(String(40),nullable=False);created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),default=utc_now,nullable=False);report_run: Mapped[ReportGenerationRun]=db.relationship(back_populates="references");report_section: Mapped[ReportSectionRecord]=db.relationship()


class InvestigationPackageSequence(db.Model):
    """Durable yearly counter for non-reusable investigation-package references."""

    __tablename__ = "investigation_package_sequences"
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)

class MeridianPackageImport(db.Model):
    __tablename__="meridian_package_imports"
    __table_args__=(db.UniqueConstraint("case_id","package_id","manifest_sha256",name="uq_meridian_package_case_identity"),CheckConstraint("status IN ('IMPORTING','COMPLETE','PARTIAL','FAILED')",name="ck_meridian_package_import_status"))
    id:Mapped[int]=mapped_column(primary_key=True);package_id:Mapped[str]=mapped_column(String(80),nullable=False,index=True);manifest_sha256:Mapped[str]=mapped_column(String(64),nullable=False,index=True);package_schema_version:Mapped[str]=mapped_column(String(20),nullable=False);source_environment:Mapped[str]=mapped_column(String(120),nullable=False);source_run_reference:Mapped[str]=mapped_column(String(40),nullable=False,index=True);case_id:Mapped[int]=mapped_column(ForeignKey("cases.id",ondelete="CASCADE"),nullable=False,index=True);imported_by_user_id:Mapped[int|None]=mapped_column(ForeignKey("users.id",ondelete="SET NULL"),index=True);status:Mapped[str]=mapped_column(String(12),nullable=False,default="IMPORTING",index=True);artifact_count:Mapped[int]=mapped_column(Integer,nullable=False,default=0);imported_count:Mapped[int]=mapped_column(Integer,nullable=False,default=0);skipped_count:Mapped[int]=mapped_column(Integer,nullable=False,default=0);failed_count:Mapped[int]=mapped_column(Integer,nullable=False,default=0);created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,default=utc_now);completed_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True));error_summary:Mapped[str|None]=mapped_column(Text)
    case=relationship("Case");imported_by=relationship("User");artifacts:Mapped[list["MeridianPackageArtifactImport"]]=relationship(back_populates="package_import",cascade="all, delete-orphan")

class MeridianPackageArtifactImport(db.Model):
    __tablename__="meridian_package_artifact_imports"
    __table_args__=(db.UniqueConstraint("package_import_id","artifact_id",name="uq_meridian_import_artifact"),CheckConstraint("status IN ('PENDING','IMPORTED','SKIPPED','FAILED')",name="ck_meridian_artifact_import_status"))
    id:Mapped[int]=mapped_column(primary_key=True);package_import_id:Mapped[int]=mapped_column(ForeignKey("meridian_package_imports.id",ondelete="CASCADE"),nullable=False,index=True);artifact_id:Mapped[str]=mapped_column(String(100),nullable=False,index=True);evidence_id:Mapped[int|None]=mapped_column(ForeignKey("evidence.id",ondelete="SET NULL"),index=True);source_category:Mapped[str]=mapped_column(String(40),nullable=False);source_sha256:Mapped[str]=mapped_column(String(64),nullable=False,index=True);status:Mapped[str]=mapped_column(String(12),nullable=False,default="PENDING",index=True);error_summary:Mapped[str|None]=mapped_column(Text);created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,default=utc_now)
    package_import:Mapped[MeridianPackageImport]=relationship(back_populates="artifacts");evidence=relationship("Evidence")


class InvestigationPackage(db.Model):
    """Metadata for one case-scoped, metadata/results-only ZIP export."""

    __tablename__ = "investigation_packages"
    __table_args__ = (
        CheckConstraint(
            "status IN ('Completed','Completed With Warnings','Failed')",
            name="ck_investigation_packages_status",
        ),
        CheckConstraint(
            "integrity_status IN ('Verified','Mismatch','Missing','Not Checked')",
            name="ck_investigation_packages_integrity",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    package_reference: Mapped[str] = mapped_column(
        String(16), unique=True, nullable=False, index=True
    )
    case_id: Mapped[int] = mapped_column(
        ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    storage_filename: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="Completed", index=True
    )
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    source_snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    integrity_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="Not Checked", index=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    included_artifacts_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    warning_summary: Mapped[str | None] = mapped_column(Text)
    generated_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    generated_by: Mapped[str] = mapped_column(String(120), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )

    case: Mapped[Case] = relationship(back_populates="investigation_packages")
    generator: Mapped[User | None] = relationship(foreign_keys=[generated_by_id])


class ForensicToolRunSequence(db.Model):
    """Atomic yearly sequence for durable external-tool run references."""

    __tablename__ = "forensic_tool_run_sequences"
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class ForensicToolRun(db.Model):
    """Immutable provenance envelope for one case-scoped external-tool run."""

    __tablename__ = "forensic_tool_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('Prepared','Running','Awaiting External Analysis','Awaiting Import',"
            "'Completed','Completed With Warnings','Failed','Unavailable')",
            name="ck_forensic_tool_runs_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    run_reference: Mapped[str] = mapped_column(String(17), unique=True, nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidence.id", ondelete="RESTRICT"), nullable=False, index=True)
    tool_id: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    tool_name: Mapped[str] = mapped_column(String(80), nullable=False)
    tool_version: Mapped[str | None] = mapped_column(String(40))
    invocation_type: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(35), nullable=False, index=True)
    operator_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    operator_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    selected_operation: Mapped[str | None] = mapped_column(String(80))
    input_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    post_run_sha256: Mapped[str | None] = mapped_column(String(64))
    input_integrity_status: Mapped[str] = mapped_column(String(20), nullable=False)
    workspace_reference: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    structured_result_json: Mapped[str | None] = mapped_column(Text)
    result_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    actual_execution: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    result_category: Mapped[str] = mapped_column(String(40), nullable=False, default="FORENSIC_TOOL_RESULT")
    error_summary: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    case: Mapped[Case] = relationship()
    evidence: Mapped[Evidence] = relationship()
    operator: Mapped[User | None] = relationship()
    artifacts: Mapped[list["ForensicToolArtifact"]] = relationship(back_populates="run", cascade="all, delete-orphan")
    custody_events: Mapped[list["ForensicToolCustodyEvent"]] = relationship(back_populates="run", cascade="all, delete-orphan", order_by="ForensicToolCustodyEvent.created_at")


class ForensicToolArtifact(db.Model):
    """Hashed derived output; never represented as original evidence."""

    __tablename__ = "forensic_tool_artifacts"
    id: Mapped[int] = mapped_column(primary_key=True)
    artifact_reference: Mapped[str] = mapped_column(String(25), unique=True, nullable=False, index=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("forensic_tool_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidence.id", ondelete="RESTRICT"), nullable=False, index=True)
    artifact_type: Mapped[str] = mapped_column(String(50), nullable=False)
    storage_filename: Mapped[str] = mapped_column(String(120), nullable=False)
    media_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    parser_name: Mapped[str] = mapped_column(String(80), nullable=False)
    is_derived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    run: Mapped[ForensicToolRun] = relationship(back_populates="artifacts")
    case: Mapped[Case] = relationship()
    evidence: Mapped[Evidence] = relationship()


class ForensicToolCustodyEvent(db.Model):
    """Append-only lifecycle receipt for a tool handoff or execution."""

    __tablename__ = "forensic_tool_custody_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("forensic_tool_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    actor: Mapped[str] = mapped_column(String(120), nullable=False)
    detail: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, index=True)

    run: Mapped[ForensicToolRun] = relationship(back_populates="custody_events")


class ForensicAcquisitionSequence(db.Model):
    """Atomic yearly sequence for non-reusable acquisition references."""

    __tablename__ = "forensic_acquisition_sequences"
    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_number: Mapped[int] = mapped_column(Integer, nullable=False)


class ForensicAcquisition(db.Model):
    """Read-only, case-scoped RAW/DD acquisition with source/image verification."""

    __tablename__ = "forensic_acquisitions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PREPARED','READING SOURCE','WRITING IMAGE','HASHING','VERIFYING','COMPLETE','FAILED')",
            name="ck_forensic_acquisitions_status",
        ),
        CheckConstraint("image_format IN ('RAW/DD')", name="ck_forensic_acquisitions_format"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    acquisition_reference: Mapped[str] = mapped_column(String(19), unique=True, nullable=False)
    case_id: Mapped[int] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_id: Mapped[int | None] = mapped_column(ForeignKey("evidence.id", ondelete="RESTRICT"), nullable=True, unique=True)
    source_description: Mapped[str] = mapped_column(String(300), nullable=False)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    source_original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    source_size: Mapped[int | None] = mapped_column(Integer)
    source_sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    image_filename: Mapped[str | None] = mapped_column(String(255))
    image_format: Mapped[str] = mapped_column(String(20), nullable=False, default="RAW/DD")
    image_size: Mapped[int | None] = mapped_column(Integer)
    image_sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    integrity_status: Mapped[str] = mapped_column(String(20), nullable=False, default="Not Checked", index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="PREPARED", index=True)
    acquisition_method: Mapped[str] = mapped_column(String(160), nullable=False)
    acquisition_tool: Mapped[str] = mapped_column(String(120), nullable=False)
    operator_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    operator_snapshot: Mapped[str] = mapped_column(String(120), nullable=False)
    authorization_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    provenance: Mapped[str | None] = mapped_column(Text)
    error_summary: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, index=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    case: Mapped[Case] = relationship()
    evidence: Mapped[Evidence | None] = relationship()
    operator: Mapped[User | None] = relationship()
    events: Mapped[list["ForensicAcquisitionEvent"]] = relationship(
        back_populates="acquisition", cascade="all, delete-orphan",
        order_by="ForensicAcquisitionEvent.created_at",
    )


class ForensicAcquisitionEvent(db.Model):
    """Durable real acquisition-stage receipt; never a simulated progress bar."""

    __tablename__ = "forensic_acquisition_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    acquisition_id: Mapped[int] = mapped_column(ForeignKey("forensic_acquisitions.id", ondelete="CASCADE"), nullable=False, index=True)
    stage: Mapped[str] = mapped_column(String(40), nullable=False)
    detail: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, index=True)

    acquisition: Mapped[ForensicAcquisition] = relationship(back_populates="events")


class ForensicWorker(db.Model):
    """Revocable non-browser identity for an authorized forensic workstation."""

    __tablename__ = "forensic_workers"

    id: Mapped[int] = mapped_column(primary_key=True)
    worker_reference: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    token_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    allowed_tools_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    created_by: Mapped[User | None] = relationship(foreign_keys=[created_by_id])
    jobs: Mapped[list["ForensicWorkerJob"]] = relationship(back_populates="worker")


class ForensicWorkerJob(db.Model):
    """Allowlisted lease connecting a cloud run to one authenticated worker."""

    __tablename__ = "forensic_worker_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('Queued','Leased','Completed','Failed','Cancelled')",
            name="ck_forensic_worker_jobs_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    job_reference: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("forensic_tool_runs.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    worker_id: Mapped[int | None] = mapped_column(
        ForeignKey("forensic_workers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    tool_id: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    operation_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Queued", index=True)
    source_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_summary: Mapped[str | None] = mapped_column(Text)

    run: Mapped[ForensicToolRun] = relationship()
    worker: Mapped[ForensicWorker | None] = relationship(back_populates="jobs")
