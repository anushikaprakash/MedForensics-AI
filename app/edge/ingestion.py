"""Authenticated edge telemetry ingestion and provenance creation."""

import json
from datetime import datetime, timezone

from app.digital_twin.models import TelemetryRecord
from app.extensions import db
from app.security.audit import record_event

from .batching import process_edge_batches
from .services import complete_session, session_for_event
from .validators import EdgeValidationError, validate_telemetry


def _reject(session, device, error: EdgeValidationError, *, duplicate=False):
    session.events_received += 1
    session.events_rejected += 1
    if duplicate:
        session.duplicate_events += 1
    db.session.commit()
    record_event(
        "Edge telemetry rejected", "Edge Gateway", "Denied",
        case_id=device.assigned_case_id,
        target_type="EdgeSession", target_id=session.id,
        target_reference=session.session_reference,
        details={"reason_code": error.code, "device_reference": device.edge_reference},
    )
    raise error


def ingest_telemetry(device, payload: dict) -> dict:
    """Validate one event and feed accepted records into the shared evidence bridge."""

    try:
        event = validate_telemetry(payload)
    except EdgeValidationError as error:
        session = session_for_event(device, {})
        _reject(session, device, error)

    session = session_for_event(device, event)
    sequence = event["sequence"]
    if sequence == session.last_sequence:
        _reject(
            session, device,
            EdgeValidationError("duplicate_sequence", "Duplicate telemetry sequence was rejected."),
            duplicate=True,
        )
    if sequence < session.last_sequence:
        _reject(
            session, device,
            EdgeValidationError("out_of_order_sequence", "Replay or out-of-order telemetry was rejected."),
        )

    warning = None
    if sequence > session.last_sequence + 1:
        first_missing = session.last_sequence + 1
        last_missing = sequence - 1
        missing_count = last_missing - first_missing + 1
        session.sequence_gap_count += missing_count
        warning = (
            f"Missing sequence {first_missing}" if missing_count == 1
            else f"Missing sequences {first_missing}-{last_missing}"
        )

    received_at = datetime.now(timezone.utc)
    record = TelemetryRecord(
        session_id=None,
        edge_device_id=device.id,
        edge_session_id=session.id,
        edge_sequence=sequence,
        sequence_number=sequence,
        event_identifier=f"{session.session_reference}-E{sequence:08d}",
        source_type="Medical Device",
        source_reference=device.edge_reference,
        simulated_timestamp=received_at,
        gateway_received_at=received_at,
        device_uptime_ms=event["device_uptime_ms"],
        time_source="Gateway UTC",
        protocol_version=event["protocol"],
        event_category=event["category"],
        event_action=event["event_type"],
        severity=event["severity"],
        username="edge_demo_account" if event["category"] == "Authentication" else None,
        ip_address="10.255.0.10" if event["category"] == "Authentication" else None,
        hostname=f"{device.edge_reference.lower()}-gateway" if event["category"] == "Authentication" else None,
        device_id=(device.digital_twin_device.device_id if device.digital_twin_device else device.edge_reference),
        message=event["message"],
        payload_json=json.dumps(event["metadata"], separators=(",", ":"), sort_keys=True),
        ingestion_status="Generated",
    )
    db.session.add(record)
    session.events_received += 1
    session.events_accepted += 1
    session.last_sequence = sequence
    session.status = "Active"
    device.last_sequence = sequence
    device.last_seen_at = received_at
    device.status = "Connected"
    db.session.commit()

    force = event["event_type"] in {"device_stopped", "device_disconnected"}
    evidence = process_edge_batches(session, force=force)
    if force:
        complete_session(session, "Completed" if event["event_type"] == "device_stopped" else "Disconnected")
        db.session.commit()
    record_event(
        "Edge telemetry accepted", "Edge Gateway", "Success",
        case_id=device.assigned_case_id,
        target_type="TelemetryRecord", target_id=record.id,
        target_reference=record.event_identifier,
        details={
            "device_reference": device.edge_reference,
            "session_reference": session.session_reference,
            "sequence": sequence,
            "event_type": event["event_type"],
            "sequence_warning": warning,
            "evidence_batches": len(evidence),
        },
    )
    return {
        "accepted": True,
        "device_reference": device.edge_reference,
        "session_reference": session.session_reference,
        "event_identifier": record.event_identifier,
        "sequence": sequence,
        "sequence_warning": warning,
        "evidence_batches": len(evidence),
    }
