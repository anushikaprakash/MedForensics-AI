"""Secret-free JSON and spreadsheet-safe CSV edge-session exports."""

import csv
import io


def _safe_cell(value) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text


def session_document(session) -> dict:
    from app.version import APP_VERSION
    device = session.edge_device
    return {
        "application_version": APP_VERSION,
        "synthetic_edge_lab": True,
        "physical_hardware_validation": (
            "PENDING" if device.hardware_type == "ESP32 Synthetic IoMT Device" else "NOT APPLICABLE"
        ),
        "device": {
            "reference": device.edge_reference,
            "display_name": device.display_name,
            "hardware_type": device.hardware_type,
            "transport": device.transport,
            "protocol": device.protocol_version,
            "assigned_case": device.assigned_case.case_number,
            "twin_device": device.digital_twin_device.device_reference if device.digital_twin_device else None,
        },
        "session": {
            "reference": session.session_reference,
            "status": session.status,
            "started_at": session.started_at.isoformat(),
            "ended_at": session.ended_at.isoformat() if session.ended_at else None,
            "events_received": session.events_received,
            "events_accepted": session.events_accepted,
            "events_rejected": session.events_rejected,
            "duplicate_events": session.duplicate_events,
            "sequence_gap_count": session.sequence_gap_count,
        },
        "events": [
            {
                "identifier": row.event_identifier,
                "sequence": row.edge_sequence,
                "gateway_received_at": row.gateway_received_at.isoformat() if row.gateway_received_at else None,
                "device_uptime_ms": row.device_uptime_ms,
                "time_source": row.time_source,
                "category": row.event_category,
                "event_type": row.event_action,
                "severity": row.severity,
                "message": row.message,
                "ingestion_status": row.ingestion_status,
                "evidence_number": row.evidence.evidence_number if row.evidence else None,
                "normalized_event_number": row.normalized_event.event_number if row.normalized_event else None,
            }
            for row in session.telemetry
        ],
    }


def session_csv(session) -> str:
    output = io.StringIO(newline="")
    columns = (
        "application_version", "device_reference", "session_reference", "event_identifier", "sequence",
        "gateway_received_at", "device_uptime_ms", "time_source", "category",
        "event_type", "severity", "message", "ingestion_status", "evidence_number",
        "normalized_event_number",
    )
    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()
    document = session_document(session)
    for event in document["events"]:
        writer.writerow({
            "application_version": document["application_version"],
            "device_reference": session.edge_device.edge_reference,
            "session_reference": session.session_reference,
            "event_identifier": event["identifier"],
            **{key: _safe_cell(value) for key, value in event.items() if key != "identifier"},
        })
    return output.getvalue()
