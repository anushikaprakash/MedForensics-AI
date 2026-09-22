"""Mandatory atomic receipts for critical ORM writes.

Registered by both factories. Receipts use the SAME database transaction as
the protected flush, never a second after-response commit. A receipt describes
a state write, not successful completion of a multi-step workflow. See
docs/FINAL_PHASE1.md for scope and the offline/direct-SQL trust boundary.
"""
import json

from flask import current_app, has_app_context, has_request_context, request
from flask_login import current_user
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.models import SecurityAuditLog, utc_now
from .audit import AuditPersistenceError, request_ip


CRITICAL_TABLES = frozenset({
    "users", "case_assignments", "cases", "evidence", "evidence_audit_logs",
    "normalized_events", "parsing_runs", "timeline_runs", "timeline_entries",
    "detection_runs", "forensic_findings", "finding_event_links", "claims",
    "verification_runs", "investigator_verification_reviews",
    "report_configurations", "report_generation_runs", "report_section_records",
    "report_reference_links", "meridian_package_imports",
    "meridian_package_artifact_imports", "investigation_packages",
})


def _stage_receipt(session, rows):
    """Core insert avoids recursive flush; failures abort the protected flush."""
    actor = current_user if has_request_context() and current_user.is_authenticated else None
    connection = session.connection()
    year = utc_now().year
    from sqlalchemy import text
    number = connection.execute(text(
        "INSERT INTO security_audit_sequences(year,last_number) VALUES(:year,1) "
        "ON CONFLICT(year) DO UPDATE SET last_number=last_number+1 RETURNING last_number"
    ), {"year": year}).scalar_one()
    case_ids = {getattr(row, "case_id", None) for row in rows} - {None}
    # Only allowlisted structural identifiers; never field values or file paths.
    details = {"tables": sorted({row.__tablename__ for row in rows}),
               "record_count": len(rows), "case_ids": sorted(case_ids),
               "meaning": "State write and this receipt share one transaction; not workflow completion."}
    connection.execute(SecurityAuditLog.__table__.insert().values(
        event_reference=f"SEC-{year}-{number:06d}", user_id=getattr(actor, "id", None),
        username_snapshot=getattr(actor, "username", "Application service"),
        action="Critical state transaction", category="Transaction Receipt", outcome="Recorded",
        case_id=next(iter(case_ids)) if len(case_ids) == 1 else None,
        target_type="Transaction", details=json.dumps(details, sort_keys=True),
        ip_address=request_ip(), request_method=request.method if has_request_context() else None,
        request_path=request.path[:300] if has_request_context() else None,
    ))


@event.listens_for(Session, "before_flush")
def protect_critical_flush(session, flush_context, instances):
    if not has_app_context() or not current_app.extensions.get("critical_audit_policy"):
        return
    rows = [row for row in set(session.new) | set(session.dirty) | set(session.deleted)
            if getattr(row, "__tablename__", None) in CRITICAL_TABLES
            and (row in session.new or row in session.deleted or session.is_modified(row, include_collections=False))]
    if not rows:
        return
    try:
        _stage_receipt(session, rows)
    except Exception as error:
        current_app.logger.error("Required audit receipt failed; critical transaction cannot complete.")
        raise AuditPersistenceError("Required audit persistence failed; no unaudited completion is allowed.") from error


def register_transaction_audit(app):
    app.extensions["critical_audit_policy"] = True

    @app.errorhandler(AuditPersistenceError)
    def audit_unavailable(error):
        from app.extensions import db
        db.session.rollback()
        return "Required audit storage is unavailable. The operation was not completed; contact an administrator.", 503
