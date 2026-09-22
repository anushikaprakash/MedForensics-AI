"""Read-only live-state projections computed from persisted forensic records."""

from app.detection.services import latest_successful_run as latest_detection
from app.timeline.services import latest_successful_run as latest_timeline


def session_state(session) -> dict:
    timeline = latest_timeline(session.case_id) if session.case_id else None
    detection = latest_detection(session.case_id) if session.case_id else None
    timeline_entries = timeline.total_events if timeline else 0
    detection_events = detection.events_analyzed if detection else 0
    high_critical = sum(finding.severity in {"High", "Critical"} for finding in detection.findings) if detection else 0
    return {
        "session_reference": session.session_reference,
        "scenario_code": session.scenario_code,
        "status": session.status,
        "speed_multiplier": session.speed_multiplier,
        "simulated_time": session.current_simulated_time.isoformat() if session.current_simulated_time else None,
        "generated_events": session.generated_event_count,
        "ingested_events": session.ingested_event_count,
        "evidence_batches": len(session.batches),
        "timeline_entries": timeline_entries,
        "new_events_since_timeline": max(0, session.ingested_event_count - timeline_entries),
        "timeline_ready": bool(timeline),
        "findings": detection.findings_created if detection else 0,
        "high_critical_findings": high_critical,
        "new_events_since_detection": max(0, session.ingested_event_count - detection_events),
        "detection_ready": bool(detection),
        "systems_online": sum(item.status == "Online" for item in session.hospital.systems),
        "devices_online": sum(item.status == "Online" for item in session.hospital.devices),
        "integrity_verified_batches": sum(bool(item.evidence and item.evidence.integrity_status == "Verified") for item in session.batches),
        "parsed_events": sum(bool(row.normalized_event_id) for row in session.telemetry),
        "latest_events": [
            {
                "identifier": row.event_identifier,
                "timestamp": row.simulated_timestamp.isoformat() if row.simulated_timestamp else None,
                "source": row.source_reference,
                "category": row.event_category,
                "action": row.event_action,
                "severity": row.severity,
                "username": row.username,
                "ip_address": row.ip_address,
                "device_id": row.device_id,
                "message": row.message,
                "ingestion_status": row.ingestion_status,
                "evidence_number": row.evidence.evidence_number if row.evidence else None,
                "evidence_id": row.evidence_id,
                "normalized_event_number": row.normalized_event.event_number if row.normalized_event else None,
                "normalized_event_id": row.normalized_event_id,
            }
            for row in session.telemetry[-20:]
        ],
    }
