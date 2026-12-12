"""Application-wide authentication, authorization, timeout, and header hooks."""

from datetime import datetime, timezone

from flask import abort, current_app, g, redirect, request, session, url_for
from flask_login import current_user, logout_user

from app.extensions import db

from .audit import record_event
from .permissions import endpoint_allowed, resolve_case_id


PUBLIC_ENDPOINTS = {
    "auth.login", "main.health", "static", "edge.telemetry",
    "forensic_worker.heartbeat", "forensic_worker.claim", "forensic_worker.download",
    "forensic_worker.result", "forensic_worker.failure",
    "monitoring_api.health", "monitoring_api.events", "monitoring_api.demo",
    "medforensics_connector.connector_health", "medforensics_connector.connector_security_events",
    "medforensics_connector.connector_demo", "medforensics_connector.connector_evidence_package",
}

AUDIT_ACTIONS = {
    "cases.create": "Case created",
    "cases.edit": "Case updated",
    "cases.update_status": "Case status changed",
    "cases.delete": "Case deleted",
    "evidence.upload": "Evidence uploaded",
    "evidence.download": "Evidence downloaded",
    "evidence.edit": "Evidence metadata updated",
    "evidence.verify": "Evidence integrity verification run",
    "evidence.delete": "Evidence deleted",
    "events.parse": "Evidence parsing run",
    "timeline.build": "Timeline generation",
    "timeline.bookmark": "Timeline annotation changed",
    "timeline.importance": "Timeline annotation changed",
    "timeline.note": "Timeline annotation changed",
    "detection.run": "Detection execution",
    "detection.status": "Finding review",
    "detection.note": "Finding review note changed",
    "detection.conclusion": "Finding conclusion changed",
    "claims.verify_claim_route": "Claim verification",
    "claims.review": "Claim verification review",
    "reports.create": "Report generation",
    "reports.verify": "Report integrity verification",
    "reports.pdf": "Report downloaded",
    "reports.html": "Report downloaded",
    "reports.json_download": "Report downloaded",
    "reports.manifest": "Report manifest downloaded",
    "reports.preview": "Report preview accessed",
    "research.new_experiment": "Research experiment created",
    "research.run_experiment": "Research experiment executed",
    "research.manual_timing": "Research manual timing recorded",
    "research.replay": "Synthetic research replay changed",
    "investigation.parse_pending": "Pending evidence parsing run",
    "investigation.create_package_route": "Investigation package generated",
    "investigation.package_verify": "Investigation package integrity verification",
    "investigation.package_download": "Investigation package downloaded",
    "investigation.archive_case": "Case archive state changed",
    "investigation.restore_case": "Case archive state changed",
    "monitoring.request_collection": "Monitoring collection requested",
    "monitoring.investigate": "Incident investigation started",
    "monitoring.create_case_route": "Incident converted to case",
    "monitoring.disposition": "Incident disposition changed",
}


def _utc_timestamp() -> float:
    return datetime.now(timezone.utc).timestamp()


def register_security_hooks(app) -> None:
    from .transactions import register_transaction_audit
    register_transaction_audit(app)
    @app.before_request
    def enforce_security_policy():
        endpoint = request.endpoint or ""
        if current_app.config.get("ENVIRONMENT_NAME") == "production" and not request.is_secure:
            abort(400)
        if endpoint in PUBLIC_ENDPOINTS:
            return None
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        actor = current_user._get_current_object()
        db.session.refresh(actor, attribute_names=["is_active", "session_version", "must_change_password"])
        if not current_user.is_active:
            logout_user()
            session.clear()
            return redirect(url_for("auth.login"))

        now = _utc_timestamp()
        last_activity = session.get("last_activity")
        timeout = current_app.config["SESSION_TIMEOUT_MINUTES"] * 60
        stored_version = session.get("session_version")
        if (last_activity and now - float(last_activity) > timeout) or stored_version != current_user.session_version:
            username = current_user.username
            record_event("Session invalidated", "Authentication", "Success", details={"reason": "timeout_or_version"})
            logout_user()
            session.clear()
            return redirect(url_for("auth.login", expired=1, next=request.full_path.rstrip("?")))
        session["last_activity"] = now
        session.permanent = True

        if current_user.must_change_password and endpoint not in {
            "auth.change_password", "auth.logout", "auth.account", "static"
        }:
            return redirect(url_for("auth.change_password"))

        case_id = resolve_case_id(endpoint, request.view_args or {})
        g.authorized_case_id = case_id
        if not endpoint_allowed(current_user, endpoint, case_id):
            record_event(
                "Access denied", "Authorization", "Denied", case_id=case_id,
                target_type="Endpoint", target_reference=endpoint,
            )
            abort(404 if case_id is not None else 403)
        if (
            case_id is not None
            and request.method not in {"GET", "HEAD", "OPTIONS"}
            and endpoint not in {
                "investigation.restore_case", "investigation.package_verify",
                "evidence.verify", "reports.verify",
            }
        ):
            from app.models import Case
            case = db.session.get(Case, case_id)
            if case is not None and case.is_archived:
                record_event(
                    "Archived case mutation denied", "Authorization", "Denied",
                    case_id=case_id, target_type="Endpoint", target_reference=endpoint,
                )
                abort(403)
        return None

    @app.after_request
    def apply_security_headers(response):
        endpoint = request.endpoint or ""
        is_download = endpoint.endswith("download") or endpoint in {"evidence.download", "reports.pdf", "reports.html", "reports.json_download", "reports.manifest", "reports.preview", "timeline.export", "detection.export", "claims.export", "research.export_csv", "research.export_json", "research.report_html", "research.report_json", "research.report_pdf", "digital_twin.export", "edge.export_json", "edge.export_csv", "investigation.package_download"}
        is_mutation = request.method not in {"GET", "HEAD", "OPTIONS"}
        if (
            current_user.is_authenticated
            and not endpoint.startswith(("auth.", "admin.", "security."))
            and ((is_mutation and response.status_code not in {403, 404}) or (is_download and response.status_code < 400))
        ):
            action = AUDIT_ACTIONS.get(endpoint)
            if action is None and endpoint.startswith("ai_assistant."):
                action = "AI analysis execution"
            outcome = "Success" if not is_mutation else getattr(g, "audit_outcome", "Not Verified")
            if response.status_code >= 500:
                outcome = "Failed"
            elif response.status_code >= 400:
                outcome = "Rejected"
            record_event(
                action or f"Route action: {endpoint}", "Forensic Activity", outcome,
                case_id=getattr(g, "authorized_case_id", None), target_type="Endpoint",
                target_reference=endpoint,
            )
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; font-src 'self'; object-src 'none'; "
            "base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if current_user.is_authenticated or request.endpoint not in {"main.health", "static"}:
            response.headers["Cache-Control"] = "no-store"
        if current_app.config.get("ENABLE_HSTS") and current_app.config.get("HTTPS_ENABLED"):
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response
