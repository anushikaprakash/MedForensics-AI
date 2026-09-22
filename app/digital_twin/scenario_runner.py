"""Materialize validated telemetry records for a simulation clock step."""

import json

from app.extensions import db

from .models import TelemetryRecord
from .simulator import apply_clock_step
from .telemetry import generate_telemetry
from .validators import validate_telemetry


def run_step(session) -> list[TelemetryRecord]:
    sequence = generate_telemetry(session.hospital, session.scenario_code, session.random_seed)
    selected = apply_clock_step(session, sequence)
    valid_sources = {
        *(item.system_reference for item in session.hospital.systems),
        *(item.device_reference for item in session.hospital.devices),
    }
    rows = []
    for record in selected:
        validate_telemetry(record, valid_sources)
        row = TelemetryRecord(
            session_id=session.id,
            sequence_number=record["sequence_number"],
            event_identifier=record["event_identifier"],
            source_type=record["source_type"],
            source_reference=record["source_reference"],
            simulated_timestamp=record["simulated_timestamp"],
            event_category=record["event_category"],
            event_action=record["event_action"],
            severity=record["severity"],
            username=record.get("username"),
            ip_address=record.get("ip_address"),
            hostname=record.get("hostname"),
            device_id=record.get("device_id"),
            message=record["message"],
            payload_json=json.dumps(record["payload"], sort_keys=True),
        )
        db.session.add(row)
        rows.append(row)
    db.session.commit()
    return rows

