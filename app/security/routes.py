"""Auditor-facing security events and deployment posture pages."""

import csv
import io
import os
from datetime import datetime, time, timezone
from pathlib import Path

from flask import abort, current_app, make_response, render_template, request, url_for
from sqlalchemy import or_
from flask_login import current_user

from app.extensions import db
from app.models import Case, SecurityAuditLog, User
from .permissions import case_scope_statement

from . import security


def _audit_scope(statement):
    """Administrators see global logs; auditors see only authorized case logs.

    Unassociated and multi-case receipts remain administrator-only because their
    details cannot safely be partitioned into individual case permissions.
    """
    if current_user.role == 'Administrator':
        return statement
    cases = case_scope_statement(current_user, include_research=True).with_only_columns(Case.id).order_by(None)
    return statement.where(SecurityAuditLog.case_id.in_(cases))


def _filters(statement):
    username = request.args.get("username", "").strip()[:80]
    action = request.args.get("action", "").strip()[:80]
    category = request.args.get("category", "").strip()[:40]
    outcome = request.args.get("outcome", "").strip()[:20]
    case_id = request.args.get("case_id", "").strip()
    search = request.args.get("search", "").strip()[:150]
    if username:
        statement = statement.where(SecurityAuditLog.username_snapshot.ilike(f"%{username}%"))
    if action:
        statement = statement.where(SecurityAuditLog.action == action)
    if category:
        statement = statement.where(SecurityAuditLog.category == category)
    if outcome:
        statement = statement.where(SecurityAuditLog.outcome == outcome)
    if case_id.isdigit():
        statement = statement.where(SecurityAuditLog.case_id == int(case_id))
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        statement = statement.where(or_(
            SecurityAuditLog.event_reference.ilike(pattern, escape="\\"),
            SecurityAuditLog.target_reference.ilike(pattern, escape="\\"),
            SecurityAuditLog.request_path.ilike(pattern, escape="\\"),
        ))
    for key, comparison in (("date_from", ">="), ("date_to", "<=")):
        raw = request.args.get(key, "")
        try:
            parsed = datetime.strptime(raw, "%Y-%m-%d").date() if raw else None
        except ValueError:
            parsed = None
        if parsed:
            boundary = datetime.combine(parsed, time.min if comparison == ">=" else time.max, tzinfo=timezone.utc)
            statement = statement.where(
                SecurityAuditLog.created_at >= boundary if comparison == ">=" else SecurityAuditLog.created_at <= boundary
            )
    return statement


@security.get("/audit")
def audit_list():
    statement = _filters(_audit_scope(db.select(SecurityAuditLog))).order_by(SecurityAuditLog.created_at.desc(), SecurityAuditLog.id.desc())
    page = db.paginate(statement, page=request.args.get("page", 1, type=int), per_page=50, max_per_page=50, error_out=False)
    categories = db.session.scalars(_audit_scope(db.select(SecurityAuditLog.category)).distinct().order_by(SecurityAuditLog.category)).all()
    actions = db.session.scalars(_audit_scope(db.select(SecurityAuditLog.action)).distinct().order_by(SecurityAuditLog.action)).all()
    def page_url(number):
        values = request.args.to_dict()
        values["page"] = number
        return url_for("security.audit_list", **values)
    return render_template("security/audit_list.html", page=page, categories=categories, actions=actions, page_url=page_url)


@security.get("/audit/<int:event_id>")
def audit_detail(event_id):
    event = db.session.scalar(_audit_scope(db.select(SecurityAuditLog)).where(SecurityAuditLog.id == event_id))
    if event is None:
        abort(404)
    return render_template("security/audit_detail.html", event=event)


def _csv_safe(value) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text


@security.get("/audit/export.csv")
def audit_export():
    statement = _filters(_audit_scope(db.select(SecurityAuditLog))).order_by(SecurityAuditLog.created_at.desc()).limit(10000)
    records = db.session.scalars(statement).all()
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(("Event Reference", "UTC Time", "Username", "Action", "Category", "Outcome", "Case ID", "Target", "IP Address", "Method", "Path", "Details"))
    for event in records:
        writer.writerow(tuple(_csv_safe(value) for value in (
            event.event_reference, event.created_at.isoformat(), event.username_snapshot, event.action,
            event.category, event.outcome, event.case_id, event.target_reference, event.ip_address,
            event.request_method, event.request_path, event.details,
        )))
    response = make_response(output.getvalue())
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = 'attachment; filename="medforensics_security_audit.csv"'
    return response


def readiness_checks():
    """Return secret-free application and storage readiness information."""
    from .readiness import additional_checks
    try:
        db.session.execute(db.text("SELECT 1"))
        database_state = ("Reachable", True)
    except Exception:
        database_state = ("Unavailable", False)

    def storage_state(config_key: str) -> tuple[str, bool]:
        location = Path(current_app.config[config_key])
        usable = location.is_dir() and os.access(location, os.R_OK | os.W_OK)
        return ("Readable and writable" if usable else "Unavailable", usable)

    return [
        ("Application version", f"v{current_app.config['APP_VERSION']}", True),
        ("Environment", current_app.config.get("ENVIRONMENT_NAME"), current_app.config.get("ENVIRONMENT_NAME") in {"development", "testing", "production"}),
        ("Debug disabled", "Yes" if not current_app.debug else "No", not current_app.debug),
        ("CSRF protection", "Enabled" if current_app.config.get("WTF_CSRF_ENABLED") else "Disabled", bool(current_app.config.get("WTF_CSRF_ENABLED"))),
        ("Secure cookies", "Enabled" if current_app.config.get("SESSION_COOKIE_SECURE") else "HTTP development mode", bool(current_app.config.get("SESSION_COOKIE_SECURE")) or current_app.config.get("ENVIRONMENT_NAME") != "production"),
        ("Login throttling", "Enabled" if current_app.config.get("RATELIMIT_ENABLED") else "Disabled", bool(current_app.config.get("RATELIMIT_ENABLED"))),
        ("Database", f"{db.engine.url.get_backend_name()} / {database_state[0]}", database_state[1]),
        ("Evidence storage", *storage_state("UPLOAD_FOLDER")),
        ("Report storage", *storage_state("REPORT_FOLDER")),
        ("Backup storage", *storage_state("BACKUP_FOLDER")),
        ("Investigation package storage", *storage_state("PACKAGE_FOLDER")),
        ("AI service", "Enabled and configured" if current_app.config.get("AI_ENABLED") else "Disabled", not current_app.config.get("AI_ENABLED") or bool(current_app.config.get("OPENAI_API_KEY") and current_app.config.get("OPENAI_MODEL"))),
    ] + additional_checks()


@security.get("/security/status")
def status():
    return render_template("security/status.html", checks=readiness_checks())
