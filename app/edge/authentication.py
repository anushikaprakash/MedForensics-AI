"""Local bearer-token authentication for the machine-only edge endpoint."""

import hmac
import ipaddress
from dataclasses import dataclass

from flask import current_app, request

from app.extensions import db

from .models import EdgeDevice
from .provisioning import token_digest


@dataclass(frozen=True)
class EdgeAuthenticationError(RuntimeError):
    status_code: int
    code: str
    safe_message: str

    def __str__(self) -> str:
        return self.safe_message


def token_reference(token: str) -> str | None:
    reference, separator, secret = token.partition(".")
    if not separator or not secret or not reference.startswith("EDGE-") or len(reference) > 20:
        return None
    return reference


def edge_rate_key() -> str:
    value = request.headers.get("Authorization", "")
    token = value[7:] if value.startswith("Bearer ") else ""
    return token_reference(token) or f"invalid:{request.remote_addr or 'unknown'}"


def _is_loopback(value: str | None) -> bool:
    try:
        return bool(value and ipaddress.ip_address(value).is_loopback)
    except ValueError:
        return False


def authenticate_request() -> EdgeDevice:
    if not current_app.config.get("EDGE_ENABLED"):
        raise EdgeAuthenticationError(404, "edge_disabled", "The local edge gateway is disabled.")
    if current_app.config.get("EDGE_REQUIRE_LOOPBACK") and not _is_loopback(request.remote_addr):
        raise EdgeAuthenticationError(403, "local_only", "The edge gateway accepts only local connections.")
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer ") or header.count(" ") != 1:
        raise EdgeAuthenticationError(401, "authentication_required", "A valid device bearer token is required.")
    token = header[7:]
    reference = token_reference(token)
    device = db.session.scalar(
        db.select(EdgeDevice).where(EdgeDevice.edge_reference == reference)
    ) if reference else None
    if device is None or not hmac.compare_digest(device.token_hash, token_digest(token)):
        raise EdgeAuthenticationError(401, "invalid_token", "A valid device bearer token is required.")
    if not device.is_enabled or device.status == "Revoked":
        raise EdgeAuthenticationError(403, "device_disabled", "This edge device is disabled or revoked.")
    return device
