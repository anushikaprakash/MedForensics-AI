"""Append-only, secret-safe security audit logging."""

import json
from typing import Any

from flask import current_app, has_request_context, request
from flask_login import current_user

from app.extensions import db
from app.models import SecurityAuditLog, SecurityAuditSequence, utc_now


SENSITIVE_MARKERS = ("password", "secret", "token", "cookie", "authorization", "api_key")


class AuditPersistenceError(RuntimeError):
    """Required transaction receipt failed; the caller must roll back."""


def _safe_value(value: Any, key: str = "") -> Any:
    if any(marker in key.lower() for marker in SENSITIVE_MARKERS):
        return "[REDACTED]"
    if isinstance(value, dict):
        return {str(k)[:80]: _safe_value(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe_value(item) for item in value[:50]]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return str(value)[:500]


def request_ip() -> str | None:
    if not has_request_context():
        return None
    # ProxyFix already selects the configured trusted hop. Never reparse an
    # attacker-supplied leftmost X-Forwarded-For value here.
    return (request.remote_addr or "")[:45] or None


def _next_reference() -> str:
    year = utc_now().year
    number = db.session.execute(db.text(
        "INSERT INTO security_audit_sequences(year,last_number) VALUES(:year,1) "
        "ON CONFLICT(year) DO UPDATE SET last_number=last_number+1 RETURNING last_number"
    ), {"year": year}).scalar_one()
    return f"SEC-{year}-{number:06d}"


def record_event(
    action: str,
    category: str,
    outcome: str = "Success",
    *,
    user=None,
    case_id: int | None = None,
    target_type: str | None = None,
    target_id: int | None = None,
    target_reference: str | None = None,
    details: dict | str | None = None,
    commit: bool = True,
) -> SecurityAuditLog | None:
    """Record an auditable event without ever serializing request form values."""

    try:
        actor = user
        if actor is None and has_request_context() and current_user.is_authenticated:
            actor = current_user._get_current_object()
        safe_details = _safe_value(details) if details is not None else None
        event = SecurityAuditLog(
            event_reference=_next_reference(),
            user_id=getattr(actor, "id", None),
            username_snapshot=getattr(actor, "username", None),
            action=action[:80],
            category=category[:40],
            outcome=outcome[:20],
            case_id=case_id,
            target_type=(target_type or "")[:50] or None,
            target_id=target_id,
            target_reference=(target_reference or "")[:80] or None,
            ip_address=request_ip(),
            user_agent_summary=(request.user_agent.string[:200] if has_request_context() else None),
            request_method=(request.method[:10] if has_request_context() else None),
            request_path=(request.path[:300] if has_request_context() else None),
            details=(json.dumps(safe_details, sort_keys=True)[:4000] if safe_details is not None else None),
        )
        db.session.add(event)
        if commit:
            db.session.commit()
        else:
            db.session.flush()
        return event
    except AuditPersistenceError:
        db.session.rollback()
        raise
    except Exception:
        db.session.rollback()
        current_app.logger.error("Optional security audit event could not be persisted; audit coverage is degraded.")
        return None
