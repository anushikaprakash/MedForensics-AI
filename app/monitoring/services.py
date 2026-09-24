"""Bounded collection, normalization, analysis, correlation, and preservation."""

from datetime import datetime, timedelta, timezone
from io import BytesIO
import json

from flask import current_app
from sqlalchemy import text
from werkzeug.datastructures import FileStorage

from app.cases.services import create_case
from app.detection.services import run_detection
from app.evidence.services import store_evidence_file
from app.extensions import db
from app.mfai.services import analyze_event, availability
from app.models import Case, CaseAssignment, FindingEventLink, ForensicFinding, MFAIAnalysisRun, NormalizedEvent, utc_now
from app.services.parsing_service import parse_evidence
from app.timeline.services import build_timeline

from .models import (CollectorState, IncidentCandidate, IncidentEventLink,
                     IncidentFindingLink, IncidentMFAILink, MonitoringEvent)
from .providers import MeridianCollector


def collector_state() -> CollectorState:
    row = db.session.scalar(db.select(CollectorState).where(CollectorState.provider_id == "meridian"))
    if row is None:
        row = CollectorState(provider_id="meridian", display_name="Meridian Collector")
        db.session.add(row); db.session.commit()
    return row


def provider() -> MeridianCollector:
    return MeridianCollector(
        current_app.config.get("MERIDIAN_BASE_URL", ""),
        current_app.config.get("MERIDIAN_MONITORING_TOKEN", ""),
        current_app.config.get("MONITORING_HTTP_TIMEOUT_SECONDS", 5),
    )


def _timestamp(value) -> datetime:
    if isinstance(value, datetime):
        return value
    if not value:
        return utc_now()
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _buffer_case() -> Case:
    case = db.session.scalar(db.select(Case).where(Case.origin == "Monitoring Buffer"))
    if case is None:
        case = create_case(
            title="Synthetic Monitoring Evidence Buffer", hospital_name="Meridian Care Hospital (Synthetic)",
            incident_type="Other", description="Rolling, retention-controlled buffer for authenticated synthetic Meridian telemetry.",
            status="Open", priority="Low", investigator_name="Monitoring Service",
            is_research_case=True, origin="Monitoring Buffer",
        )
        db.session.commit()
    return case


def collect_once() -> dict:
    state = collector_state(); state.last_attempt_at = utc_now(); state.poll_requested = False
    maximum = max(1, min(int(current_app.config.get("MONITORING_QUEUE_MAX", 500)), 5000))
    queued = db.session.scalar(db.select(db.func.count(MonitoringEvent.id)).where(MonitoringEvent.processing_state == "Received")) or 0
    capacity = maximum - queued
    if capacity <= 0:
        state.status = "BACKPRESSURE"; state.error_summary = "Pending queue reached its configured bound."
        db.session.commit(); return {"received": 0, "fetched": 0, "has_more": False, "backpressure": True}
    batch_size = min(capacity, max(1, min(int(current_app.config.get("MONITORING_BATCH_SIZE", 25)), 100)))
    try:
        payload = provider().fetch(state.cursor, batch_size)
        rows = payload.get("events") if isinstance(payload, dict) else None
        if not isinstance(rows, list) or payload.get("synthetic") is not True:
            raise ValueError("Provider returned an invalid synthetic feed envelope.")
        retention = timedelta(hours=max(1, int(current_app.config.get("MONITORING_RETENTION_HOURS", 72))))
        added = 0
        for item in rows:
            external = str(item.get("event_id") or "")[:100]
            if not external or db.session.scalar(db.select(MonitoringEvent.id).where(MonitoringEvent.provider_id == "meridian", MonitoringEvent.external_event_id == external)):
                continue
            timestamp = _timestamp(item.get("timestamp"))
            row = MonitoringEvent(
                provider_id="meridian", external_event_id=external, event_timestamp=timestamp,
                source_type=str(item.get("source_type") or "System")[:40],
                source_system=str(item.get("source_system") or "Meridian")[:150],
                identity=str(item.get("username"))[:150] if item.get("username") else None,
                hostname=str(item.get("hostname"))[:150] if item.get("hostname") else None,
                device_id=str(item.get("device_id"))[:150] if item.get("device_id") else None,
                category=str(item.get("event_category") or "Other")[:40],
                action=str(item.get("event_action"))[:150] if item.get("event_action") else None,
                severity=str(item.get("severity") or "Unknown")[:20],
                description=str(item.get("description") or external)[:4000],
                raw_payload_json=json.dumps(item, sort_keys=True, default=str), expires_at=utc_now() + retention,
            )
            db.session.add(row); added += 1
        state.cursor = max(state.cursor, int(payload.get("next_cursor", state.cursor)))
        state.received_count += added; state.status = "CONNECTED"; state.last_success_at = utc_now(); state.error_summary = None
        db.session.commit(); return {
            "received": added, "fetched": len(rows),
            "has_more": bool(payload.get("has_more")),
            "cursor": state.cursor, "backpressure": False,
        }
    except Exception as error:
        db.session.rollback(); state = collector_state(); state.status = "DISCONNECTED"
        state.error_summary = str(error)[:500]; state.failed_count += 1; state.last_attempt_at = utc_now(); db.session.commit()
        return {"received": 0, "fetched": 0, "has_more": False, "error": state.error_summary}


def _evidence_json(rows: list[MonitoringEvent]) -> bytes:
    events = []
    for row in rows:
        item = json.loads(row.raw_payload_json)
        item.update({"timestamp": row.event_timestamp.isoformat() if row.event_timestamp else None,
                     "source_system": row.source_system, "username": row.identity,
                     "hostname": row.hostname, "device_id": row.device_id,
                     "event_category": row.category, "event_action": row.action,
                     "severity": row.severity, "description": row.description})
        events.append(item)
    return json.dumps({"provider": "meridian", "synthetic": True, "events": events}, sort_keys=True).encode("utf-8")


def process_once() -> dict:
    limit = max(1, min(int(current_app.config.get("MONITORING_BATCH_SIZE", 25)), 100))
    rows = db.session.scalars(db.select(MonitoringEvent).where(MonitoringEvent.processing_state == "Received").order_by(MonitoringEvent.id).limit(limit)).all()
    if not rows:
        cleanup_expired(); return {"processed": 0, "incidents": 0}
    case = _buffer_case(); content = _evidence_json(rows)
    try:
        evidence = store_evidence_file(
            case.id, FileStorage(stream=BytesIO(content), filename=f"meridian-stream-{utc_now().strftime('%Y%m%dT%H%M%SZ')}.json", content_type="application/json"),
            {"original_filename": f"meridian-stream-{rows[0].id}-{rows[-1].id}.json", "file_extension": ".json", "mime_type": "application/json", "file_size": len(content)},
            {"evidence_type": "Hospital Server Log", "source_system": "Meridian Authenticated Collector", "description": "Automatic bounded synthetic telemetry batch.", "uploaded_by": "Monitoring Service", "notes": "Collected through authenticated polling; synthetic data only."},
        )
        parse_evidence(evidence, "Monitoring Service")
        normalized = db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.evidence_id == evidence.id).order_by(NormalizedEvent.id)).all()
        if len(normalized) != len(rows):
            raise RuntimeError("Normalization count did not match the validated collector batch.")
        for source, event in zip(rows, normalized):
            source.evidence_id = evidence.id; source.normalized_event_id = event.id; source.processing_state = "Normalized"
        db.session.commit()
        detection = run_detection(case)
        for source in rows:
            source.rule_state = "Completed"
            event = db.session.get(NormalizedEvent, source.normalized_event_id)
            if availability().get("available"):
                try:
                    view = analyze_event(event)
                    source.mfai_run_id = view.get("id") if view else None
                    source.mfai_state = "Completed" if source.mfai_run_id else "Skipped"
                except Exception as error:
                    source.mfai_state = "Failed"; source.error_summary = f"MFAI: {type(error).__name__}"
            else:
                source.mfai_state = "Skipped"
            source.processing_state = "Processed"
        db.session.commit()
        incidents = correlate(rows, detection.id)
        state = collector_state(); state.normalized_count += len(rows); db.session.commit()
        cleanup_expired()
        return {"processed": len(rows), "incidents": len(incidents), "evidence_id": evidence.id}
    except Exception as error:
        db.session.rollback()
        for item in rows:
            current = db.session.get(MonitoringEvent, item.id)
            current.processing_state = "Failed"; current.rule_state = "Failed"; current.mfai_state = "Failed"; current.error_summary = str(error)[:500]
        state = collector_state(); state.failed_count += len(rows); db.session.commit()
        return {"processed": 0, "incidents": 0, "error": str(error)}


def _incident_number() -> str:
    year = utc_now().year
    number = db.session.execute(text("INSERT INTO incident_sequences(year,last_number) VALUES(:year,1) ON CONFLICT(year) DO UPDATE SET last_number=last_number+1 RETURNING last_number"), {"year": year}).scalar_one()
    return f"INC-{year}-{number:05d}"


def correlate(rows: list[MonitoringEvent], detection_run_id: int) -> list[IncidentCandidate]:
    event_ids = [row.normalized_event_id for row in rows if row.normalized_event_id]
    findings = db.session.scalars(db.select(ForensicFinding).join(FindingEventLink).where(
        ForensicFinding.detection_run_id == detection_run_id,
        FindingEventLink.normalized_event_id.in_(event_ids),
    ).distinct()).all() if event_ids else []
    mfai_runs = [db.session.get(MFAIAnalysisRun, row.mfai_run_id) for row in rows if row.mfai_run_id]
    flagged = [run for run in mfai_runs if run and run.predicted_class != "NORMAL"]
    high_events = [row for row in rows if row.severity in {"High", "Critical"}]
    sources = sorted({row.source_system or row.source_type or "Unknown" for row in rows})
    severe_findings = [finding for finding in findings if finding.severity in {"High", "Critical"}]
    deterministic_context = len(high_events) >= 2 and len({row.category for row in high_events}) >= 2
    burst_context = len(high_events) >= 3 and len({row.action for row in high_events if row.action}) >= 2
    # A severe rule result must be supported by elevated source telemetry.
    # This prevents routine dense EHR activity from becoming an incident solely
    # because a deliberately sensitive investigation rule fired on a normal
    # control batch. Multiple high-severity categories remain an independent,
    # transparent deterministic correlation path.
    rule_context = bool(severe_findings and high_events)
    if not rule_context and not deterministic_context and not burst_context:
        return []
    severity = "Critical" if any(x.severity == "Critical" for x in [*severe_findings, *high_events]) else "High"
    basis = {
        "logic_version": "incident-correlation-1.0",
        "rule_support": [f.finding_number for f in findings],
        "severe_rule_support": [f.finding_number for f in severe_findings],
        "severity_context": [r.external_event_id for r in high_events],
        "source_diversity": len(sources),
        "mfai_support": [r.run_reference for r in flagged],
        "decision": (
            "severe deterministic rule with elevated source telemetry" if rule_context else
            "multiple high-severity categories" if deterministic_context else
            "repeated high-severity actions with distinct observable actions"
        ),
        "ai_alone_is_never_sufficient": True,
    }
    first = min(row.event_timestamp or row.received_at for row in rows); last = max(row.event_timestamp or row.received_at for row in rows)
    incident = IncidentCandidate(
        incident_number=_incident_number(), severity=severity,
        title=(severe_findings[0].title if severe_findings else "Correlated Meridian security activity")[:200],
        summary="Synthetic Meridian activity met transparent correlation criteria and requires human review.",
        first_seen=first, last_seen=last, systems_json=json.dumps(sources),
        mfai_classes_json=json.dumps(sorted({run.predicted_class for run in flagged})),
        correlation_basis_json=json.dumps(basis, sort_keys=True), event_count=len(rows),
        finding_count=len(findings), evidence_count=len({row.evidence_id for row in rows if row.evidence_id}),
    )
    db.session.add(incident); db.session.flush()
    for row in rows:
        row.frozen = True; db.session.add(IncidentEventLink(incident_id=incident.id, monitoring_event_id=row.id))
    for finding in findings:
        db.session.add(IncidentFindingLink(incident_id=incident.id, finding_id=finding.id))
    for run in mfai_runs:
        if run: db.session.add(IncidentMFAILink(incident_id=incident.id, mfai_run_id=run.id))
    db.session.commit(); return [incident]


def create_case_from_incident(incident: IncidentCandidate, user) -> Case:
    if incident.case_id:
        return db.session.get(Case, incident.case_id)
    rows = [link.monitoring_event for link in incident.event_links]
    content = _evidence_json(rows)
    case = create_case(
        title=f"{incident.title} ({incident.incident_number})", hospital_name="Meridian Care Hospital (Synthetic)",
        incident_type="Other", description=f"Human-confirmed case created from {incident.incident_number}. {incident.summary}",
        status="Under Investigation", priority=incident.severity, investigator_name=user.display_name,
        origin="Incident", source_incident_id=incident.id,
    )
    db.session.flush()
    db.session.add(CaseAssignment(case_id=case.id, user_id=user.id, access_level="Owner", assigned_by_id=user.id))
    db.session.commit()
    evidence = store_evidence_file(
        case.id, FileStorage(stream=BytesIO(content), filename=f"{incident.incident_number}-preserved.json", content_type="application/json"),
        {"original_filename": f"{incident.incident_number}-preserved.json", "file_extension": ".json", "mime_type": "application/json", "file_size": len(content)},
        {"evidence_type": "Hospital Server Log", "source_system": "Meridian Authenticated Collector", "description": f"Frozen event window {incident.first_seen.isoformat()} through {incident.last_seen.isoformat()}; sources: {', '.join(json.loads(incident.systems_json))}.", "uploaded_by": user.username, "notes": f"Incident {incident.incident_number}; collection mechanism: authenticated Meridian polling; synthetic telemetry."},
        audit_details=f"Preserved from {incident.incident_number}; SHA-256 recorded; source event window frozen.",
    )
    parse_evidence(evidence, user)
    build_timeline(case); run_detection(case)
    for event in db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.evidence_id == evidence.id).order_by(NormalizedEvent.id)).all():
        if availability().get("available"):
            analyze_event(event)
    incident.case_id = case.id; incident.preserved_evidence_id = evidence.id; incident.status = "Case Created"
    incident.reviewed_by_id = user.id; incident.reviewed_at = utc_now(); db.session.commit()
    return case


def cleanup_expired() -> int:
    expired = db.session.scalars(db.select(MonitoringEvent).where(MonitoringEvent.expires_at < utc_now(), MonitoringEvent.frozen.is_(False))).all()
    count = len(expired)
    for row in expired:
        db.session.delete(row)
    db.session.commit(); return count


def metrics() -> dict:
    state = collector_state()
    return {
        "received": db.session.scalar(db.select(db.func.count(MonitoringEvent.id))) or 0,
        "normalized": db.session.scalar(db.select(db.func.count(MonitoringEvent.id)).where(MonitoringEvent.normalized_event_id.is_not(None))) or 0,
        "active_incidents": db.session.scalar(db.select(db.func.count(IncidentCandidate.id)).where(IncidentCandidate.status.in_(("New", "Investigating")))) or 0,
        "rule_findings": db.session.scalar(db.select(db.func.count(IncidentFindingLink.id))) or 0,
        "mfai_flagged": db.session.scalar(db.select(db.func.count(MonitoringEvent.id)).join(MFAIAnalysisRun, MonitoringEvent.mfai_run_id == MFAIAnalysisRun.id).where(MFAIAnalysisRun.predicted_class != "NORMAL")) or 0,
        "incident_cases": db.session.scalar(db.select(db.func.count(Case.id)).where(Case.origin == "Incident")) or 0,
        "collector": state,
        "queue_depth": db.session.scalar(db.select(db.func.count(MonitoringEvent.id)).where(MonitoringEvent.processing_state == "Received")) or 0,
    }
