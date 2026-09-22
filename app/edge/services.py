"""Transactional orchestration for edge devices and their bounded sessions."""

from datetime import datetime, timezone

from app.extensions import db

from .constants import GATEWAY_VERSION, PROTOCOL_VERSION
from .models import EdgeSession
from .provisioning import _reference


def active_session(device) -> EdgeSession | None:
    return db.session.scalar(
        db.select(EdgeSession).where(
            EdgeSession.edge_device_id == device.id,
            EdgeSession.status.in_(("Connected", "Active")),
        ).order_by(EdgeSession.created_at.desc(), EdgeSession.id.desc())
    )


def start_session(device) -> EdgeSession:
    session = EdgeSession(
        session_reference=_reference("session", "EDGESESSION"),
        edge_device_id=device.id,
        status="Connected",
        transport=device.transport,
        protocol_version=PROTOCOL_VERSION,
        gateway_version=GATEWAY_VERSION,
    )
    device.last_sequence = 0
    db.session.add(session)
    db.session.flush()
    return session


def complete_session(session, status="Completed") -> None:
    session.status = status
    session.ended_at = datetime.now(timezone.utc)


def session_for_event(device, event) -> EdgeSession:
    session = active_session(device)
    if (
        session and event.get("event_type") == "device_started" and
        event.get("sequence") == 1 and event.get("device_uptime_ms", 0) <= 60_000 and
        session.last_sequence
    ):
        last_event = session.telemetry[-1] if session.telemetry else None
        if last_event is not None and last_event.event_action != "device_started":
            complete_session(session, "Disconnected")
            session = None
    return session or start_session(device)
