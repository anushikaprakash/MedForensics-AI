"""Central role and case-assignment authorization rules."""

from flask import current_app, request

from app.extensions import db
from app.models import (
    AIAnalysisRun, MFAIAnalysisRun, Case, CaseAssignment, Claim, ConnectedInvestigation, DetectionRun, Evidence, InvestigationPackage,
    ForensicAcquisition, ForensicFinding, ForensicToolArtifact, ForensicToolRun, NormalizedEvent, ReportGenerationRun, TimelineEntry,
    TimelineRun, VerificationRun,
)


WRITE_LEVELS = {"Owner", "Contributor"}
REVIEW_ENDPOINTS = {"claims.review", "detection.status", "events.mfai_review"}
DOWNLOAD_ENDPOINTS = {
    "evidence.download", "reports.pdf", "reports.html", "reports.json_download",
    "reports.manifest", "reports.preview", "timeline.export", "detection.export",
    "claims.export",
}


def active_assignment(user_id: int, case_id: int) -> CaseAssignment | None:
    return db.session.scalar(
        db.select(CaseAssignment).where(
            CaseAssignment.user_id == user_id,
            CaseAssignment.case_id == case_id,
            CaseAssignment.is_active.is_(True),
        )
    )


def can_read_case(user, case_id: int) -> bool:
    if user.role == "Administrator":
        return True
    if user.role == "Auditor" and current_app.config.get("AUDITOR_GLOBAL_ACCESS"):
        return True
    return active_assignment(user.id, case_id) is not None


def can_view_case(user, case_id: int) -> bool:
    return can_read_case(user, case_id)


def can_write_case(user, case_id: int) -> bool:
    if user.role == "Administrator":
        return True
    if user.role != "Investigator":
        return False
    assignment = active_assignment(user.id, case_id)
    return bool(assignment and assignment.access_level in WRITE_LEVELS)


def can_edit_case(user, case_id: int) -> bool:
    return can_write_case(user, case_id)


def can_manage_evidence(user, case_id: int) -> bool:
    return can_write_case(user, case_id)


def can_download_evidence(user, case_id: int) -> bool:
    return can_read_case(user, case_id) and (
        user.role != "Reviewer" or current_app.config.get("REVIEWER_CAN_DOWNLOAD_EVIDENCE")
    )


def can_run_analysis(user, case_id: int) -> bool:
    return can_write_case(user, case_id)


def can_review_findings(user, case_id: int) -> bool:
    assignment = active_assignment(user.id, case_id) if user.role != "Administrator" else None
    return user.role == "Administrator" or can_write_case(user, case_id) or bool(
        user.role == "Reviewer" and assignment and assignment.access_level in {"Reviewer", "Owner", "Contributor"}
    )


def can_generate_reports(user, case_id: int) -> bool:
    return can_write_case(user, case_id)


def can_manage_users(user) -> bool:
    return user.role == "Administrator"


def can_view_audit_logs(user) -> bool:
    return user.role in {"Administrator", "Auditor"}


def case_scope_statement(user, include_research: bool = False):
    statement = db.select(Case)
    if not include_research:
        statement = statement.where(Case.is_research_case.is_(False))
    if user.role == "Administrator" or (
        user.role == "Auditor" and current_app.config.get("AUDITOR_GLOBAL_ACCESS")
    ):
        return statement
    return statement.join(CaseAssignment).where(
        CaseAssignment.user_id == user.id, CaseAssignment.is_active.is_(True)
    )


def resolve_case_id(endpoint: str | None, values: dict) -> int | None:
    """Resolve direct and indirect object identifiers to their owning case."""

    if endpoint == 'security.audit_detail':
        # This event_id identifies SecurityAuditLog, NOT NormalizedEvent.
        # The audit route applies its own centralized case-scoped SQL projection.
        return None

    if "case_id" in values:
        return values["case_id"]
    if (endpoint or "").startswith("digital_twin.") and "session_id" in values:
        from app.digital_twin.models import SimulationSession
        row = db.session.get(SimulationSession, values["session_id"])
        return row.case_id if row else None
    if (endpoint or "").startswith("edge."):
        if "device_id" in values:
            from app.edge.models import EdgeDevice
            row = db.session.get(EdgeDevice, values["device_id"])
            return row.assigned_case_id if row else None
        if "edge_session_id" in values:
            from app.edge.models import EdgeSession
            row = db.session.get(EdgeSession, values["edge_session_id"])
            return row.edge_device.assigned_case_id if row else None
    mappings = {
        "evidence_id": (Evidence, lambda row: row.case_id),
        "event_id": (NormalizedEvent, lambda row: row.case_id),
        "finding_id": (ForensicFinding, lambda row: row.case_id),
        "claim_id": (Claim, lambda row: row.case_id),
        "entry_id": (TimelineEntry, lambda row: row.timeline_run.case_id),
    }
    if "mfai_run_id" in values:
        row = db.session.get(MFAIAnalysisRun, values["mfai_run_id"])
        return row.case_id if row else None
    if "investigation_id" in values:
        row = db.session.get(ConnectedInvestigation, values["investigation_id"])
        return row.case_id if row else None
    if "acquisition_id" in values:
        row = db.session.get(ForensicAcquisition, values["acquisition_id"])
        return row.case_id if row else None
    for key, (model, resolver) in mappings.items():
        if key in values:
            row = db.session.get(model, values[key])
            return resolver(row) if row else None
    if "run_id" in values:
        model = None
        blueprint = (endpoint or "").split(".", 1)[0]
        if blueprint == "timeline":
            model = TimelineRun
        elif blueprint == "detection":
            model = DetectionRun
        elif blueprint == "ai_assistant":
            model = AIAnalysisRun
        elif blueprint == "claims":
            model = VerificationRun
        elif blueprint == "reports":
            model = ReportGenerationRun
        elif blueprint == "forensic_tools":
            model = ForensicToolRun
        if model:
            row = db.session.get(model, values["run_id"])
            return row.case_id if row else None
    if "package_id" in values:
        row = db.session.get(InvestigationPackage, values["package_id"])
        return row.case_id if row else None
    if "artifact_id" in values:
        row = db.session.get(ForensicToolArtifact, values["artifact_id"])
        return row.case_id if row else None
    return None


def endpoint_allowed(user, endpoint: str, case_id: int | None) -> bool:
    if endpoint.startswith("monitoring."):
        if request.method in {"GET", "HEAD", "OPTIONS"}:
            return user.role in {"Administrator", "Investigator", "Reviewer", "Auditor"}
        return user.role in {"Administrator", "Investigator"}
    if endpoint.startswith("edge."):
        if endpoint == "edge.telemetry":
            return True
        if endpoint == "edge.new_device":
            return user.role == "Administrator"
        if request.method in {"GET", "HEAD", "OPTIONS"}:
            return user.role in {"Administrator", "Investigator", "Reviewer", "Auditor"} and (
                case_id is None or can_read_case(user, case_id)
            )
        return user.role == "Administrator"
    if endpoint.startswith("digital_twin."):
        if endpoint in {"digital_twin.ground_truth_detail", "digital_twin.ground_truth_verify"}:
            return user.role in {"Administrator", "Reviewer", "Auditor"}
        if request.method in {"GET", "HEAD", "OPTIONS"}:
            return user.role in {"Administrator", "Investigator", "Reviewer", "Auditor"} and (
                case_id is None or can_read_case(user, case_id)
            )
        return user.role in {"Administrator", "Investigator"} and (
            case_id is None or can_write_case(user, case_id)
        )
    if endpoint.startswith("research."):
        if request.method in {"GET", "HEAD", "OPTIONS"}:
            return user.role in {"Administrator", "Reviewer", "Auditor"}
        return user.role == "Administrator"
    if endpoint.startswith("admin."):
        return user.role == "Administrator"
    if endpoint.startswith("security."):
        return user.role in {"Administrator", "Auditor"}
    if endpoint == "investigation.demo_center":
        return user.role == "Administrator"
    if endpoint in {
        "investigation.command_center_route", "investigation.search",
        "investigation.presentation_mode", "investigation.system_architecture",
    }:
        return True
    if endpoint == "cases.create":
        return user.role in {"Administrator", "Investigator"}
    if endpoint == "investigation.connected_start":
        return user.role in {"Administrator", "Investigator"}
    if endpoint == "cases.list_cases" or endpoint in {"main.index", "auth.account", "auth.change_password"}:
        return True
    if case_id is None:
        return True
    if not can_read_case(user, case_id):
        return False
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        if endpoint == "evidence.download" and user.role == "Reviewer":
            return bool(current_app.config.get("REVIEWER_CAN_DOWNLOAD_EVIDENCE"))
        return True
    if endpoint in REVIEW_ENDPOINTS and user.role == "Reviewer":
        assignment = active_assignment(user.id, case_id)
        return bool(assignment and assignment.access_level in {"Reviewer", "Owner", "Contributor"})
    return can_write_case(user, case_id)
