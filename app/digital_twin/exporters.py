"""Neutralized JSON/CSV exports and integrity manifest for simulation sessions."""

import csv
import hashlib
import io
import json

from .constants import SYNTHETIC_WARNING
from .live_state import session_state
from .network import topology_for


def session_payload(session) -> dict:
    from app.version import APP_VERSION
    return {
        "warning": SYNTHETIC_WARNING,
        "environment": "Synthetic Digital Twin",
        "session": {
            "reference": session.session_reference,
            "parent_reference": session.parent_session.session_reference if session.parent_session else None,
            "hospital_reference": session.hospital.twin_reference,
            "case_number": session.case.case_number if session.case else None,
            "scenario_code": session.scenario_code,
            "scenario_version": session.scenario_version,
            "application_version": APP_VERSION,
            "seed": session.random_seed,
            "speed": session.speed_multiplier,
            "status": session.status,
            "started_at": session.started_at.isoformat() if session.started_at else None,
            "completed_at": session.completed_at.isoformat() if session.completed_at else None,
            "start_simulated_time": session.telemetry[0].simulated_timestamp.isoformat() if session.telemetry and session.telemetry[0].simulated_timestamp else None,
            "end_simulated_time": session.current_simulated_time.isoformat() if session.current_simulated_time else None,
            "event_count": session.generated_event_count,
        },
        "state": session_state(session),
        "topology": topology_for(session.hospital),
        "batches": [
            {
                "batch_number": item.batch_number,
                "filename": item.filename,
                "event_count": item.event_count,
                "evidence_number": item.evidence.evidence_number if item.evidence else None,
                "sha256": item.sha256_hash,
                "status": item.status,
            }
            for item in session.batches
        ],
    }


def export_json(session) -> bytes:
    return json.dumps(session_payload(session), sort_keys=True, indent=2).encode("utf-8")


def export_csv(session) -> bytes:
    stream = io.StringIO(newline="")
    fields = ("event_identifier", "sequence_number", "timestamp", "source_type", "source_reference", "category", "action", "severity", "username", "ip_address", "hostname", "device_id", "ingestion_status", "evidence_number", "normalized_event_number")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in session.telemetry:
        writer.writerow({
            "event_identifier": row.event_identifier,
            "sequence_number": row.sequence_number,
            "timestamp": row.simulated_timestamp.isoformat() if row.simulated_timestamp else "",
            "source_type": row.source_type,
            "source_reference": row.source_reference,
            "category": row.event_category,
            "action": row.event_action,
            "severity": row.severity,
            "username": row.username or "",
            "ip_address": row.ip_address or "",
            "hostname": row.hostname or "",
            "device_id": row.device_id or "",
            "ingestion_status": row.ingestion_status,
            "evidence_number": row.evidence.evidence_number if row.evidence else "",
            "normalized_event_number": row.normalized_event.event_number if row.normalized_event else "",
        })
    return stream.getvalue().encode("utf-8")


def export_manifest(session) -> bytes:
    from app.version import APP_VERSION
    json_content, csv_content = export_json(session), export_csv(session)
    manifest = {
        "warning": SYNTHETIC_WARNING,
        "session_reference": session.session_reference,
        "scenario_code": session.scenario_code,
        "scenario_version": session.scenario_version,
        "application_version": APP_VERSION,
        "random_seed": session.random_seed,
        "hospital_reference": session.hospital.twin_reference,
        "case_number": session.case.case_number if session.case else None,
        "start_simulated_time": session.telemetry[0].simulated_timestamp.isoformat() if session.telemetry and session.telemetry[0].simulated_timestamp else None,
        "end_simulated_time": session.current_simulated_time.isoformat() if session.current_simulated_time else None,
        "event_count": session.generated_event_count,
        "artifacts": {
            "json": {"sha256": hashlib.sha256(json_content).hexdigest(), "bytes": len(json_content)},
            "csv": {"sha256": hashlib.sha256(csv_content).hexdigest(), "bytes": len(csv_content)},
        },
        "evidence": [
            {"evidence_number": batch.evidence.evidence_number, "sha256": batch.sha256_hash}
            for batch in session.batches if batch.evidence
        ],
        "provenance_chain": "Simulation Session -> Telemetry Record -> Ingestion Batch -> Evidence -> Normalized Event",
    }
    return json.dumps(manifest, sort_keys=True, indent=2).encode("utf-8")
