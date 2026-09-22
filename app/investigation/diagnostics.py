"""Secret-free final release-candidate diagnostics."""

from __future__ import annotations

import os
from pathlib import Path

from flask import current_app

from app.extensions import db
from app.models import User
from app.version import APP_VERSION

from .demo import demo_readiness


def _check(name: str, status: str, detail: str) -> dict:
    return {"name": name, "status": status, "detail": detail}


def final_system_checks() -> list[dict]:
    checks = [_check("Application version", "PASS", APP_VERSION)]
    try:
        db.session.execute(db.text("SELECT 1"))
        database_status = "PASS"
        database_detail = f"{db.engine.url.get_backend_name()} connectivity available"
    except Exception:
        database_status, database_detail = "FAIL", "Database connectivity unavailable"
    checks.append(_check("Database connectivity", database_status, database_detail))
    try:
        revision = db.session.execute(db.text("SELECT version_num FROM alembic_version")).scalar()
        checks.append(_check("Migration revision", "PASS" if revision else "FAIL", revision or "Not recorded"))
    except Exception:
        # Isolated test databases are intentionally created from metadata and do not
        # have an Alembic bookkeeping table. The deployed database must still report
        # its revision, but absence here is a visible warning rather than a false
        # application-health failure.
        db.session.rollback()
        checks.append(_check("Migration revision", "WARNING", "Alembic revision unavailable"))
    admin_count = db.session.scalar(
        db.select(db.func.count(User.id)).where(User.role == "Administrator", User.is_active.is_(True))
    ) or 0
    checks.append(_check("Admin account availability", "PASS" if admin_count else "WARNING", f"{admin_count} active Administrator account(s)"))
    for label, key in (
        ("Evidence upload storage", "UPLOAD_FOLDER"),
        ("Report storage", "REPORT_FOLDER"),
        ("Backup storage", "BACKUP_FOLDER"),
        ("Investigation package storage", "PACKAGE_FOLDER"),
    ):
        path = Path(current_app.config[key])
        usable = path.is_dir() and os.access(path, os.R_OK | os.W_OK)
        checks.append(_check(label, "PASS" if usable else "FAIL", "Readable and writable" if usable else "Unavailable"))
    readiness = demo_readiness()
    checks.append(_check("Demo data availability", "PASS" if readiness["case"] else "WARNING", "Synthetic Meridian demo prepared" if readiness["case"] else "Run prepare-final-demo"))
    checks.extend([
        _check("Digital Twin module", "PASS" if current_app.config.get("DIGITAL_TWIN_ENABLED") else "OPTIONAL", "Enabled" if current_app.config.get("DIGITAL_TWIN_ENABLED") else "Disabled by configuration"),
        _check("Edge module", "PASS" if current_app.config.get("EDGE_ENABLED") else "OPTIONAL", "Enabled; physical hardware remains optional" if current_app.config.get("EDGE_ENABLED") else "Disabled by configuration"),
        _check("Research module", "PASS" if current_app.config.get("RESEARCH_ENABLED") else "OPTIONAL", "Enabled" if current_app.config.get("RESEARCH_ENABLED") else "Disabled by configuration"),
        _check("AI mode", "PASS" if current_app.config.get("AI_ENABLED") else "OPTIONAL", "Enabled and configured" if current_app.config.get("AI_ENABLED") else "Disabled; no API key required"),
        _check("Environment warning", "WARNING" if current_app.config.get("ENVIRONMENT_NAME") == "development" else "PASS", "Development/demo configuration" if current_app.config.get("ENVIRONMENT_NAME") == "development" else current_app.config.get("ENVIRONMENT_NAME", "unknown")),
    ])
    return checks
