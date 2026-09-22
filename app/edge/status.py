"""Synthetic connection-state projection based on trusted gateway time."""

from datetime import datetime, timezone

from flask import current_app


def _as_utc(value):
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def connection_status(device, now=None) -> str:
    """Return a monitoring label; this never represents clinical availability."""

    if not device.is_enabled:
        return "Revoked" if device.status == "Revoked" else "Offline"
    last_seen = _as_utc(device.last_seen_at)
    if last_seen is None:
        return "Provisioned"
    age = ((now or datetime.now(timezone.utc)) - last_seen).total_seconds()
    if age < current_app.config["EDGE_CONNECTED_SECONDS"]:
        return "Connected"
    if age <= current_app.config["EDGE_IDLE_SECONDS"]:
        return "Idle"
    return "Offline"


def refresh_status(device, now=None) -> str:
    device.status = connection_status(device, now)
    return device.status
