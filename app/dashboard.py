"""Legacy authorization-scoped dashboard helpers retained for compatibility."""

from flask import current_app

from .ai_assistant.services import configured as ai_configured
from .extensions import db
from .models import (
    Case,
    Claim,
    Evidence,
    ForensicFinding,
    NormalizedEvent,
    ReportGenerationRun,
    SecurityAuditLog,
)
from .security.permissions import case_scope_statement


def _count(statement) -> int:
    return db.session.scalar(statement) or 0


def build_dashboard(user) -> dict:
    """Return only metrics and records belonging to cases visible to ``user``."""

    scoped = case_scope_statement(user)
    authorized_ids = list(
        db.session.scalars(scoped.with_only_columns(Case.id).order_by(None)).all()
    )
    recent_cases = db.session.scalars(
        scoped.order_by(Case.updated_at.desc(), Case.id.desc()).limit(5)
    ).all()

    if authorized_ids:
        case_filter = Case.id.in_(authorized_ids)
        evidence_filter = Evidence.case_id.in_(authorized_ids)
        event_filter = NormalizedEvent.case_id.in_(authorized_ids)
        finding_filter = ForensicFinding.case_id.in_(authorized_ids)
        claim_filter = Claim.case_id.in_(authorized_ids)
        report_filter = ReportGenerationRun.case_id.in_(authorized_ids)
        audit_filter = SecurityAuditLog.case_id.in_(authorized_ids)
        metrics = {
            "active_cases": _count(db.select(db.func.count(Case.id)).where(case_filter, Case.status.notin_(("Resolved", "Closed")))),
            "open_investigations": _count(db.select(db.func.count(Case.id)).where(case_filter, Case.status.in_(("Open", "Under Investigation")))),
            "evidence_items": _count(db.select(db.func.count(Evidence.id)).where(evidence_filter)),
            "verified_evidence": _count(db.select(db.func.count(Evidence.id)).where(evidence_filter, Evidence.integrity_status == "Verified")),
            "normalized_events": _count(db.select(db.func.count(NormalizedEvent.id)).where(event_filter)),
            "important_findings": _count(db.select(db.func.count(ForensicFinding.id)).where(finding_filter, ForensicFinding.severity.in_(("High", "Critical")))),
            "claims_awaiting_review": _count(db.select(db.func.count(Claim.id)).where(claim_filter, Claim.status.in_(("Ready for Verification", "Verified")))),
            "generated_reports": _count(db.select(db.func.count(ReportGenerationRun.id)).where(report_filter, ReportGenerationRun.status.in_(("Completed", "Completed With Warnings")))),
        }
        recent_findings = db.session.scalars(
            db.select(ForensicFinding)
            .where(finding_filter, ForensicFinding.severity.in_(("High", "Critical")))
            .order_by(ForensicFinding.created_at.desc(), ForensicFinding.id.desc())
            .limit(5)
        ).all()
        recent_activity = db.session.scalars(
            db.select(SecurityAuditLog)
            .where(audit_filter)
            .order_by(SecurityAuditLog.created_at.desc(), SecurityAuditLog.id.desc())
            .limit(6)
        ).all()
    else:
        metrics = {key: 0 for key in (
            "active_cases", "open_investigations", "evidence_items", "verified_evidence",
            "normalized_events", "important_findings", "claims_awaiting_review", "generated_reports",
        )}
        recent_findings = []
        recent_activity = []

    ai_ready, ai_message = ai_configured()
    return {
        "metrics": metrics,
        "recent_cases": recent_cases,
        "recent_findings": recent_findings,
        "recent_activity": recent_activity,
        "systems": (
            ("Evidence Parser", "Available", True),
            ("Timeline Engine", "Available", True),
            ("Detection Engine", "Available", True),
            ("AI Assistance", "Configured" if ai_ready else "Safely disabled", True),
            ("Report Generator", "Available", True),
        ),
        "ai_message": ai_message,
        "application_version": current_app.config["APP_VERSION"],
    }
