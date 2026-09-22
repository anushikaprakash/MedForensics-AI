"""Token issue and verification without storing bearer credentials."""

import hashlib
import hmac
import secrets

from flask import current_app, request

from app.extensions import db
from app.models import ForensicWorker, utc_now


def _digest(token: str) -> str:
    pepper = current_app.config["WORKER_TOKEN_PEPPER"].encode("utf-8")
    return hmac.new(pepper, token.encode("utf-8"), hashlib.sha256).hexdigest()


def issue_token(worker: ForensicWorker) -> str:
    token = f"mfw_{worker.worker_reference}_{secrets.token_urlsafe(32)}"
    worker.token_digest = _digest(token)
    return token


def authenticate_worker() -> ForensicWorker | None:
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    token = header[7:].strip()
    parts = token.split("_", 2)
    if len(parts) != 3 or parts[0] != "mfw":
        return None
    worker = db.session.scalar(
        db.select(ForensicWorker).where(
            ForensicWorker.worker_reference == parts[1], ForensicWorker.is_active.is_(True)
        )
    )
    if worker is None or not hmac.compare_digest(worker.token_digest, _digest(token)):
        return None
    worker.last_seen_at = utc_now()
    return worker
