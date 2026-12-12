"""Authorized connected-application investigation orchestration.

This module composes existing persistence and analysis services.  It performs no
active exploitation, never treats an arbitrary URL as forensic access, and only
contacts the allowlisted local OWASP Juice Shop validation service in connector
mode.
"""

from __future__ import annotations

from io import BytesIO
import json
from urllib.parse import urlsplit, urlunsplit

from flask import current_app
from sqlalchemy import text
from werkzeug.datastructures import FileStorage

from app.cases.services import create_case
from app.evidence.services import evidence_path, sha256_file, store_evidence_file
from app.evidence.validators import validate_upload
from app.extensions import db
from app.forensic_tools.adapters.base import ToolValidationError
from app.forensic_tools.constants import DISPLAY_NAMES, TOOL_IDS
from app.forensic_tools.compatibility import compatibility, compatibility_matrix
from app.forensic_tools.intelligence import correlation_summary
from app.forensic_tools.registry import registry
from app.forensic_tools.services import execute_cli, prepare_autopsy
from app.investigation.pipeline import run_forensic_pipeline
from app.mfai.services import analyze_event, availability as mfai_availability
from app.models import (
    CaseAssignment, ConnectedInvestigation, DetectionRun, Evidence,
    ForensicFinding, ForensicToolRun, MFAIAnalysisRun, MFAISequenceRun, NormalizedEvent,
    ReportGenerationRun, TimelineRun, utc_now,
)
from app.reports.constants import SECTIONS
from app.reports.services import create_configuration, generate_report, verify_pdf
from app.security.audit import record_event
from app.services.connectors import JuiceShopConnector, JuiceShopConnectorError
from app.services.connectors.juice_shop_connector import JUICE_SHOP_URL


class ConnectedInvestigationError(RuntimeError):
    pass


def canonical_url(value: str) -> str:
    parsed = urlsplit((value or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ConnectedInvestigationError("Enter a valid HTTP or HTTPS application URL.")
    if parsed.username or parsed.password:
        raise ConnectedInvestigationError("Application URLs cannot contain embedded credentials.")
    host = parsed.hostname.lower()
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    netloc = host + (f":{parsed.port}" if parsed.port else "")
    path = parsed.path.rstrip("/")
    return urlunsplit((parsed.scheme.lower(), netloc, path, "", ""))


def source_url() -> str:
    configured = str(current_app.config.get("JUICE_SHOP_BASE_URL") or "").strip()
    return canonical_url(configured or JUICE_SHOP_URL)


def _collector(investigation: ConnectedInvestigation) -> JuiceShopConnector:
    if investigation.connection_type != "CONNECTED_APPLICATION":
        raise ConnectedInvestigationError("This investigation is URL-only and has no forensic connector.")
    if canonical_url(investigation.application_url) != source_url():
        raise ConnectedInvestigationError(
            "Connected mode is restricted to the authorized local OWASP Juice Shop connector. "
            "Use URL-only mode for other authorized application URLs."
        )
    return JuiceShopConnector(
        source_url(), int(current_app.config.get("MONITORING_HTTP_TIMEOUT_SECONDS", 5)),
    )


def connector_status() -> dict:
    """Return a bounded, non-secret status that always reaches a final state."""
    try:
        return JuiceShopConnector(
            source_url(), int(current_app.config.get("MONITORING_HTTP_TIMEOUT_SECONDS", 5))
        ).health_check()
    except (JuiceShopConnectorError, ConnectedInvestigationError, ValueError) as error:
        return {
            "status": getattr(error, "state", "ERROR"),
            "service": "OFFLINE" if getattr(error, "state", None) == "OFFLINE" else "ERROR",
            "authentication": "NOT REQUIRED",
            "base_url": str(current_app.config.get("JUICE_SHOP_BASE_URL") or JUICE_SHOP_URL),
            "last_checked": utc_now().isoformat(),
            "message": str(error),
        }


def _next_reference() -> str:
    year = utc_now().year
    number = db.session.execute(text(
        "INSERT INTO connected_investigation_sequences(year,last_number) VALUES(:year,1) "
        "ON CONFLICT(year) DO UPDATE SET last_number=last_number+1 RETURNING last_number"
    ), {"year": year}).scalar_one()
    return f"INV-{year}-{number:04d}"


def create_connected_investigation(data: dict, actor) -> ConnectedInvestigation:
    application_url = canonical_url(data["application_url"])
    connection_type = data["connection_type"]
    # A nonlocal URL can still identify an authorized investigation target, but
    # it cannot claim connector access. Safely downgrade it to evidence-upload
    # mode instead of forcing the user through a failed submission.
    if connection_type == "CONNECTED_APPLICATION" and application_url != source_url():
        connection_type = "URL_ONLY_LIMITED"
    case = create_case(
        title=data["investigation_title"].strip(), hospital_name=data["application_name"].strip(),
        incident_type="Other", description=(
            "Authorized connected-application investigation. URL identification alone does not grant "
            "server, disk, memory, database, PCAP, filesystem, or private-log access."
        ), status="Open", priority="Low", investigator_name=actor.display_name,
        origin="Connected Application" if connection_type == "CONNECTED_APPLICATION" else "URL Only",
    )
    db.session.flush()
    db.session.add(CaseAssignment(case_id=case.id, user_id=actor.id, access_level="Owner", assigned_by_id=actor.id))
    row = ConnectedInvestigation(
        investigation_reference=_next_reference(), case=case,
        application_name=data["application_name"].strip(), application_url=application_url,
        connection_type=connection_type,
        connection_status="NOT_CHECKED" if connection_type == "CONNECTED_APPLICATION" else "LIMITED",
        authorization_confirmed=True, authorization_confirmed_by=actor.username,
        authorization_confirmed_at=utc_now(),
    )
    db.session.add(row)
    db.session.commit()
    record_event(
        "Authorized application investigation created", "Case Management", "Success", user=actor,
        case_id=case.id, target_type="ConnectedInvestigation", target_id=row.id,
        target_reference=row.investigation_reference,
        details={"application": row.application_name, "url": row.application_url,
                 "connection_type": row.connection_type, "authorization_confirmed": True},
    )
    return row


def _preserve_juice_shop_activity(investigation: ConnectedInvestigation, collector, actor, sessions=None) -> dict:
    sessions = list(sessions) if sessions is not None else collector.collect_activity()
    artifacts = collector.collect_artifacts(sessions)
    evidence_ids = []
    verified = []
    for artifact in artifacts:
        upload = FileStorage(
            stream=BytesIO(artifact["content"]), filename=artifact["filename"],
            content_type="application/json",
        )
        metadata = validate_upload(upload, int(current_app.config.get("MAX_CONTENT_LENGTH", 10 * 1024 * 1024)))
        provenance = artifact["provenance"]
        item = store_evidence_file(
            investigation.case_id,
            upload,
            metadata,
            {
                "evidence_type": "Structured Log / Audit Evidence",
                "source_system": "OWASP Juice Shop — Authorized external validation application",
                "description": (
                    f"Actual local Juice Shop HTTP request/response activity for the "
                    f"{provenance['scenario'].replace('_', ' ')} session."
                ),
                "uploaded_by": actor.display_name,
                "collection_method": provenance["collection_method"],
                "collected_at": utc_now(),
                "acquisition_information": (
                    f"Collector {provenance['collector']}; session {provenance['session_reference']}; "
                    f"{provenance['event_count']} actual transactions."
                ),
                "provenance": json.dumps(provenance, sort_keys=True),
                "notes": (
                    "Authorized loopback collection at 127.0.0.1:3000; request and response "
                    "hashes retained; secrets redacted; fabricated_events=false."
                ),
            },
            audit_details=(
                f"Collected from real local Juice Shop traffic by {provenance['collector']}; "
                f"session {provenance['session_reference']}; SHA-256 verified after persistence."
            ),
        )
        actual_hash = sha256_file(evidence_path(item))
        if actual_hash != artifact["sha256"] or actual_hash != item.sha256_hash:
            raise ConnectedInvestigationError(
                f"Persisted Juice Shop artifact {item.evidence_number} failed SHA-256 verification."
            )
        evidence_ids.append(item.id)
        verified.append({"evidence": item.evidence_number, "sha256": actual_hash, "verified": True})
    return {
        "sessions": sessions,
        "evidence_ids": evidence_ids,
        "verification": verified,
        "raw_event_count": sum(len(session.events) for session in sessions),
    }


def _compatible_evidence(evidence: list[Evidence], tool_id: str):
    """Return the first verified item compatible by evidence type and format."""
    return next((item for item in evidence if compatibility(item, tool_id)["compatible"]), None)


def _existing_tool_run(case_id: int, tool_id: str, evidence_id: int):
    return db.session.scalar(db.select(ForensicToolRun).where(
        ForensicToolRun.case_id == case_id, ForensicToolRun.tool_id == tool_id,
        ForensicToolRun.evidence_id == evidence_id,
        ForensicToolRun.status.in_(("Awaiting External Analysis", "Awaiting Import", "Completed", "Completed With Warnings")),
    ).order_by(ForensicToolRun.id.desc()))


def _tool_view(status: str, availability, evidence=None, run=None, detail=None):
    return {
        "status": status, "version": availability.version,
        "detected": availability.detected, "invocation_type": availability.invocation_type,
        "evidence_id": getattr(evidence, "id", None),
        "evidence_number": getattr(evidence, "evidence_number", None),
        "run_id": getattr(run, "id", None), "run_reference": getattr(run, "run_reference", None),
        "result_count": getattr(run, "result_count", 0) if run else 0,
        "detail": detail or (getattr(run, "summary", None) if run else availability.detail),
    }


def route_and_run_tools(investigation: ConnectedInvestigation, actor) -> dict:
    """Route only compatible preserved evidence to the existing adapters."""
    evidence = db.session.scalars(db.select(Evidence).where(
        Evidence.case_id == investigation.case_id, Evidence.integrity_status == "Verified"
    ).order_by(Evidence.id)).all()
    availability = registry().availability()
    targets = {tool_id: _compatible_evidence(evidence, tool_id) for tool_id in TOOL_IDS}
    statuses = {}
    for tool_id in TOOL_IDS:
        available = availability[tool_id]
        item = targets[tool_id]
        if item is None:
            example = next((compatibility(row, tool_id) for row in evidence), None)
            statuses[tool_id] = _tool_view("NO COMPATIBLE EVIDENCE", available,
                detail=(example["requirement"] if example else
                        f"No compatible evidence is available in this investigation for {DISPLAY_NAMES[tool_id]}.")
            )
            continue
        if not available.detected:
            statuses[tool_id] = _tool_view("FAILED", available, item,
                detail=f"Compatible evidence exists, but {DISPLAY_NAMES[tool_id]} is unavailable on this host.")
            continue
        if tool_id == "wireshark":
            statuses[tool_id] = _tool_view("READY", available, item,
                detail="Verified packet capture is available for optional read-only interactive review. TShark is the persisted automated path.")
            continue
        prior = _existing_tool_run(investigation.case_id, tool_id, item.id)
        try:
            if prior is not None:
                run = prior
            elif tool_id == "autopsy":
                run = prepare_autopsy(item, actor)
            else:
                run = execute_cli(item, tool_id, actor)
        except ToolValidationError as error:
            statuses[tool_id] = _tool_view("FAILED", available, item, detail=str(error))
            continue
        if tool_id == "autopsy":
            status = "DESKTOP REVIEW REQUIRED"
        elif run.status in {"Completed", "Completed With Warnings"}:
            status = "COMPLETED"
        elif run.status == "Running":
            status = "RUNNING"
        else:
            status = "FAILED"
        statuses[tool_id] = _tool_view(status, available, item, run)
    return statuses


def _summary(investigation: ConnectedInvestigation, tool_statuses: dict) -> tuple[dict, str]:
    case_id = investigation.case_id
    evidence = db.session.scalars(db.select(Evidence).where(Evidence.case_id == case_id).order_by(Evidence.id)).all()
    events = db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id == case_id)
        .order_by(NormalizedEvent.event_timestamp, NormalizedEvent.id)).all()
    detection = db.session.scalar(db.select(DetectionRun).where(
        DetectionRun.case_id == case_id, DetectionRun.is_current.is_(True)).order_by(DetectionRun.id.desc()))
    findings = list(detection.findings) if detection else []
    # Case priority becomes an evidence-derived result only after analysis.
    # The database requires one of the four supported priority values, so Low
    # is the neutral stored value while the UI presents pre-analysis cases as
    # Unassessed.
    severity_rank = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}
    investigation.case.priority = max(
        (finding.severity for finding in findings),
        key=lambda value: severity_rank.get(value, 0),
        default="Low",
    )
    mfai = db.session.scalars(db.select(MFAIAnalysisRun).where(
        MFAIAnalysisRun.case_id == case_id, MFAIAnalysisRun.status == "Completed")
        .order_by(MFAIAnalysisRun.id)).all()
    sequences = db.session.scalars(db.select(MFAISequenceRun).where(
        MFAISequenceRun.case_id == case_id, MFAISequenceRun.status == "Completed")
        .order_by(MFAISequenceRun.sequence_start, MFAISequenceRun.id)).all()
    started = next((event.event_timestamp for event in events if event.event_timestamp), None)
    ended = next((event.event_timestamp for event in reversed(events) if event.event_timestamp), None)
    selected_predictions = [row for row in mfai if row.predicted_class != "NORMAL"]
    assessment_parts = []
    if any(row.category == "Authentication" for row in findings):
        assessment_parts.append("Available evidence is consistent with suspicious authentication activity.")
    elif findings:
        assessment_parts.append("Available evidence produced one or more deterministic findings requiring review.")
    else:
        assessment_parts.append("The available evidence did not produce a current deterministic rule finding.")
    if selected_predictions:
        classes = ", ".join(sorted({row.predicted_class for row in selected_predictions}))
        assessment_parts.append(f"MFAI-Core v3 classified relevant events as {classes}; these are suggestions, not verified findings.")
    if sequences:
        strongest = max(sequences, key=lambda row: row.attack_chain_probability)
        assessment_parts.append(
            "The frozen final MFAI sequence system grouped source-linked events as "
            f"{strongest.correlation_state.replace('_', ' ').lower()} with predicted class "
            f"{strongest.predicted_class}; this remains an investigator aid."
        )
    assessment_parts.append("Preserved evidence and derived results remain source-linked and integrity-verifiable. Investigator review is required before a final conclusion.")
    summary = {
        "target_application": investigation.application_name,
        "target_url": investigation.application_url,
        "connection_method": investigation.connection_type,
        "incident_time_range": [started.isoformat() if started else None, ended.isoformat() if ended else None],
        "evidence_integrity": {"verified": sum(item.integrity_status == "Verified" for item in evidence), "total": len(evidence)},
        "important_timeline_events": [event.event_number for event in events if event.severity in {"High", "Critical"}][:20],
        "deterministic_findings": [{"reference": row.finding_number, "title": row.title, "severity": row.severity} for row in findings],
        "mfai_predictions": [{"run": row.run_reference, "event": row.normalized_event.event_number,
                              "class": row.predicted_class, "confidence": row.calibrated_confidence,
                              "flag": row.confidence_flag} for row in mfai],
        "mfai_sequence_runs": [{
            "run": row.run_reference, "event_count": row.event_count,
            "class": row.predicted_class, "class_scores": json.loads(row.class_scores_json),
            "attack_chain_probability": row.attack_chain_probability,
            "correlation_state": row.correlation_state,
            "review_required": row.review_required,
        } for row in sequences],
        "forensic_tools": tool_statuses,
        "human_review": {"state": investigation.human_review_state, "note": investigation.human_review_note},
    }
    if canonical_url(investigation.application_url) == JUICE_SHOP_URL:
        per_evidence_counts = [
            db.session.scalar(db.select(db.func.count(NormalizedEvent.id)).where(
                NormalizedEvent.evidence_id == item.id
            )) or 0
            for item in evidence
        ]
        summary.update({
            "source_identity": {
                "provider": "owasp_juice_shop_local",
                "application": "OWASP Juice Shop",
                "description": "Authorized external validation application",
                "base_url": JUICE_SHOP_URL,
                "authorized_scope": "127.0.0.1:3000 only",
            },
            "collection_method": "Local instrumented HTTP request/response collection",
            "raw_events_collected": len(events),
            "normal_control_event_count": per_evidence_counts[0] if per_evidence_counts else 0,
            "suspicious_control_event_count": per_evidence_counts[1] if len(per_evidence_counts) > 1 else 0,
            "evidence_sha256_verification": [{
                "evidence": item.evidence_number,
                "sha256": item.sha256_hash,
                "verified": item.integrity_status == "Verified",
            } for item in evidence],
            "limitations": [
                "Localhost packet capture was not required; request/response transactions were collected by the bounded instrumented fallback.",
                "No disk image or memory image was collected, so disk- and memory-specific tools have no compatible evidence.",
            ],
        })
    return summary, " ".join(assessment_parts)


def analyze_application(investigation: ConnectedInvestigation, actor) -> dict:
    if investigation.connection_type == "URL_ONLY_LIMITED":
        investigation.connection_status = "LIMITED"
        investigation.analysis_started_at = investigation.analysis_started_at or utc_now()
        evidence_count = db.session.scalar(db.select(db.func.count(Evidence.id)).where(
            Evidence.case_id == investigation.case_id)) or 0
        if not evidence_count:
            investigation.analysis_status = "NOT_STARTED"
            investigation.analysis_completed_at = None
            investigation.tool_status_json = json.dumps({tool: {"status": "AWAITING EVIDENCE", "detail": "Attach a compatible forensic artifact before analysis."} for tool in TOOL_IDS})
            investigation.assessment_text = "LIMITED FORENSIC ACCESS — CONNECTOR OR FORENSIC ARTIFACT REQUIRED. The URL identifies the authorized target but provides no private forensic access."
            investigation.combined_summary_json = json.dumps({"target_application": investigation.application_name,
                "target_url": investigation.application_url, "connection_method": "URL_ONLY_LIMITED",
                "limitations": ["No server memory, disk, database, private logs, PCAP, filesystem, or internal EHR audit records were accessed."]}, sort_keys=True)
            db.session.commit()
            return {"status": investigation.analysis_status, "limited": True, "evidence_ids": []}

        investigation.analysis_status = "RUNNING"
        db.session.commit()
        pipeline = run_forensic_pipeline(investigation.case, actor)
        if pipeline["status"] != "Completed":
            investigation.analysis_status = "FAILED"
            investigation.analysis_completed_at = utc_now()
            db.session.commit()
            raise ConnectedInvestigationError("The supplied-evidence forensic pipeline did not complete.")
        eligible = db.session.scalars(db.select(NormalizedEvent).where(
            NormalizedEvent.case_id == investigation.case_id,
            NormalizedEvent.event_timestamp.is_not(None),
        ).order_by(NormalizedEvent.event_timestamp, NormalizedEvent.id)).all()
        mfai_completed = 0
        if mfai_availability().get("available"):
            for event in eligible:
                if analyze_event(event):
                    mfai_completed += 1
        from app.mfai.sequence_services import analyze_case_sequences
        sequence_result = analyze_case_sequences(investigation.case, operator=actor)
        tools = route_and_run_tools(investigation, actor)
        investigation.tool_status_json = json.dumps(tools, sort_keys=True)
        summary, assessment = _summary(investigation, tools)
        summary["limitations"] = [
            "The target URL supplied identity only; analysis is limited to artifacts explicitly uploaded by an authorized investigator."
        ]
        investigation.combined_summary_json = json.dumps(summary, sort_keys=True)
        investigation.assessment_text = "URL-only target: no private application access was claimed. " + assessment
        investigation.analysis_status = "COMPLETED_WITH_WARNINGS"
        investigation.analysis_completed_at = utc_now()
        db.session.commit()
        record_event("URL-only supplied evidence analyzed", "Connected Investigation", "Success", user=actor,
            case_id=investigation.case_id, target_type="ConnectedInvestigation", target_id=investigation.id,
            target_reference=investigation.investigation_reference,
            details={"evidence": evidence_count, "mfai_runs": mfai_completed,
                     "analysis_status": investigation.analysis_status})
        return {"status": investigation.analysis_status, "limited": True, "pipeline": pipeline,
                "evidence_ids": [item.id for item in db.session.scalars(db.select(Evidence).where(
                    Evidence.case_id == investigation.case_id).order_by(Evidence.id)).all()],
                "mfai_completed": mfai_completed, "sequence": sequence_result, "tools": tools}

    investigation.analysis_status = "RUNNING"
    investigation.analysis_started_at = utc_now()
    db.session.commit()
    try:
        collector = _collector(investigation)
        health = collector.health_check()
        if health.get("status") != "CONNECTED":
            raise ConnectedInvestigationError(
                f"Juice Shop connector {str(health.get('status') or 'ERROR').lower()}: {health.get('message')}"
            )
        investigation.connection_status = "CONNECTED"
        investigation.connector_provider = collector.provider_id
        investigation.connector_checked_at = utc_now()
        sessions = collector.collect_activity()
        if len(sessions) != 2 or [item.scenario for item in sessions] != ["normal_control", "suspicious_control"]:
            raise ConnectedInvestigationError("Juice Shop collection did not return both controlled sessions.")
        normal_collected = _preserve_juice_shop_activity(
            investigation, collector, actor, sessions=sessions[:1]
        )
        investigation.source_run_reference = f"JS-BATCH-{utc_now().strftime('%Y%m%d%H%M%S')}"
        investigation.package_import_id = None
        db.session.commit()
        normal_pipeline = run_forensic_pipeline(investigation.case, actor)
        if normal_pipeline["status"] != "Completed":
            raise ConnectedInvestigationError("The normal-control evidence pipeline did not complete.")
        normal_events = db.session.scalars(db.select(NormalizedEvent).where(
            NormalizedEvent.case_id == investigation.case_id,
            NormalizedEvent.event_timestamp.is_not(None),
        ).order_by(NormalizedEvent.event_timestamp, NormalizedEvent.id)).all()
        normal_mfai_completed = 0
        if mfai_availability().get("available"):
            for event in normal_events:
                if analyze_event(event):
                    normal_mfai_completed += 1
        from app.mfai.sequence_services import analyze_case_sequences
        normal_sequence_result = analyze_case_sequences(investigation.case, operator=actor)

        suspicious_collected = _preserve_juice_shop_activity(
            investigation, collector, actor, sessions=sessions[1:]
        )
        pipeline = run_forensic_pipeline(investigation.case, actor)
        if pipeline["status"] != "Completed":
            raise ConnectedInvestigationError("The combined evidence pipeline did not complete.")
        eligible = db.session.scalars(db.select(NormalizedEvent).where(
            NormalizedEvent.case_id == investigation.case_id,
            NormalizedEvent.event_timestamp.is_not(None),
        ).order_by(NormalizedEvent.event_timestamp, NormalizedEvent.id)).all()
        mfai_completed = 0
        if mfai_availability().get("available"):
            for event in eligible:
                if analyze_event(event):
                    mfai_completed += 1
        sequence_result = analyze_case_sequences(investigation.case, operator=actor)
        collected = {
            "sessions": sessions,
            "evidence_ids": normal_collected["evidence_ids"] + suspicious_collected["evidence_ids"],
            "verification": normal_collected["verification"] + suspicious_collected["verification"],
            "raw_event_count": normal_collected["raw_event_count"] + suspicious_collected["raw_event_count"],
        }
        tools = route_and_run_tools(investigation, actor)
        investigation.tool_status_json = json.dumps(tools, sort_keys=True)
        summary, assessment = _summary(investigation, tools)
        summary.update({
            "source_identity": collector.identify_source(),
            "collection_method": "Local instrumented HTTP request/response collection",
            "raw_events_collected": collected["raw_event_count"],
            "normal_control_event_count": len(collected["sessions"][0].events),
            "suspicious_control_event_count": len(collected["sessions"][1].events),
            "evidence_sha256_verification": collected["verification"],
            "limitations": [
                "Localhost packet capture was not required; request/response transactions were collected by the bounded instrumented fallback.",
                "No disk image or memory image was collected, so disk- and memory-specific tools have no compatible evidence.",
            ],
        })
        investigation.combined_summary_json = json.dumps(summary, sort_keys=True)
        investigation.assessment_text = (
            "OWASP Juice Shop is an authorized external validation application. " + assessment
        )
        warnings = any(row["status"] in {"FAILED", "NO COMPATIBLE EVIDENCE", "DESKTOP REVIEW REQUIRED"} for row in tools.values())
        investigation.analysis_status = "COMPLETED_WITH_WARNINGS" if warnings else "COMPLETED"
        investigation.analysis_completed_at = utc_now()
        db.session.commit()
        record_event("Connected application analysis completed", "Connected Investigation", "Success", user=actor,
            case_id=investigation.case_id, target_type="ConnectedInvestigation", target_id=investigation.id,
            target_reference=investigation.investigation_reference,
            details={"source_run": investigation.source_run_reference,
                     "evidence": len(collected["evidence_ids"]),
                     "raw_events": collected["raw_event_count"],
                     "normal_mfai_runs": normal_mfai_completed,
                     "mfai_runs": mfai_completed, "analysis_status": investigation.analysis_status,
                     "synthetic": False})
        return {"status": investigation.analysis_status, "pipeline": pipeline,
                "evidence_ids": collected["evidence_ids"],
                "raw_event_count": collected["raw_event_count"],
                "sessions": collected["sessions"], "mfai_completed": mfai_completed,
                "normal_mfai_completed": normal_mfai_completed,
                "normal_pipeline": normal_pipeline, "normal_sequence": normal_sequence_result,
                "sequence": sequence_result, "tools": tools}
    except (JuiceShopConnectorError, ConnectedInvestigationError, OSError, ValueError) as error:
        db.session.rollback()
        investigation = db.session.get(ConnectedInvestigation, investigation.id)
        investigation.connection_status = "FAILED"
        investigation.analysis_status = "FAILED"
        investigation.analysis_completed_at = utc_now()
        investigation.assessment_text = str(error)[:1000]
        db.session.commit()
        raise ConnectedInvestigationError(str(error)) from error


def save_review(investigation: ConnectedInvestigation, state: str, note: str | None, actor):
    investigation.human_review_state = state
    investigation.human_review_note = (note or "").strip() or None
    investigation.reviewed_by_user_id = actor.id
    investigation.reviewer_snapshot = actor.username
    investigation.reviewed_at = utc_now()
    for analysis in db.session.scalars(db.select(MFAIAnalysisRun).where(
        MFAIAnalysisRun.case_id == investigation.case_id,
        MFAIAnalysisRun.status == "Completed",
    )).all():
        analysis.review_state = state
        analysis.review_note = investigation.human_review_note
        analysis.reviewed_by_user_id = actor.id
        analysis.reviewer_snapshot = actor.username
        analysis.reviewed_at = investigation.reviewed_at
    for sequence in db.session.scalars(db.select(MFAISequenceRun).where(
        MFAISequenceRun.case_id == investigation.case_id,
        MFAISequenceRun.status == "Completed",
    )).all():
        sequence.review_state = state
        sequence.review_note = investigation.human_review_note
        sequence.reviewed_by_user_id = actor.id
        sequence.reviewer_snapshot = actor.username
        sequence.reviewed_at = investigation.reviewed_at
    tools = json.loads(investigation.tool_status_json or "{}")
    summary, assessment = _summary(investigation, tools)
    investigation.combined_summary_json = json.dumps(summary, sort_keys=True)
    investigation.assessment_text = assessment
    db.session.commit()
    record_event("Connected investigation human review saved", "Connected Investigation", "Success", user=actor,
        case_id=investigation.case_id, target_type="ConnectedInvestigation", target_id=investigation.id,
        target_reference=investigation.investigation_reference, details={"review_state": state})


def generate_final_report(investigation: ConnectedInvestigation, actor) -> ReportGenerationRun:
    if investigation.analysis_status not in {"COMPLETED", "COMPLETED_WITH_WARNINGS"}:
        raise ConnectedInvestigationError("Complete application analysis before generating the final report.")
    evidence_count = db.session.scalar(db.select(db.func.count(Evidence.id)).where(
        Evidence.case_id == investigation.case_id
    )) or 0
    event_count = db.session.scalar(db.select(db.func.count(NormalizedEvent.id)).where(
        NormalizedEvent.case_id == investigation.case_id
    )) or 0
    if not evidence_count or not event_count:
        raise ConnectedInvestigationError(
            "Preserve and analyze evidence before generating the final report."
        )
    if investigation.human_review_state == "PENDING":
        raise ConnectedInvestigationError(
            "Complete the human investigator review before generating the final report."
        )
    data = {
        "report_title": f"{investigation.case.title} - Connected Forensic Investigation Report",
        "report_type": "Full Forensic Investigation Report",
        "purpose": (
            "Authorized external application validation with source-linked evidence, frozen MFAI analysis, "
            "correlation, forensic-tool routing, and human review."
        ),
        "prepared_for": investigation.application_name, "prepared_by": actor.display_name,
        "organization_name": "MedForensics AI",
    }
    for key, _title in SECTIONS:
        data[f"include_{key}"] = key != "ai_assistance"
    configuration = create_configuration(investigation.case, data)
    report = generate_report(investigation.case, configuration)
    verify_pdf(report)
    investigation.report_run_id = report.id
    db.session.commit()
    record_event("Connected investigation final report generated", "Connected Investigation", "Success", user=actor,
        case_id=investigation.case_id, target_type="ReportGenerationRun", target_id=report.id,
        target_reference=report.run_reference,
        details={"pdf_sha256": report.pdf_sha256_hash, "integrity": report.pdf_integrity_status})
    return report


def workspace_data(investigation: ConnectedInvestigation) -> dict:
    case_id = investigation.case_id
    evidence = db.session.scalars(db.select(Evidence).where(Evidence.case_id == case_id).order_by(Evidence.id)).all()
    events = db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id == case_id)
        .order_by(NormalizedEvent.event_timestamp, NormalizedEvent.id)).all()
    timeline = db.session.scalar(db.select(TimelineRun).where(TimelineRun.case_id == case_id, TimelineRun.is_current.is_(True)))
    detection = db.session.scalar(db.select(DetectionRun).where(DetectionRun.case_id == case_id, DetectionRun.is_current.is_(True)))
    findings = list(detection.findings) if detection else []
    mfai = db.session.scalars(db.select(MFAIAnalysisRun).where(MFAIAnalysisRun.case_id == case_id)
        .order_by(MFAIAnalysisRun.id)).all()
    from app.mfai.services import v3_input_features
    mfai_rows = []
    for run in mfai:
        try:
            scores = json.loads(run.class_scores_json or "{}")
            explanation = json.loads(run.explanation_json or "{}")
        except json.JSONDecodeError:
            scores, explanation = {}, {}
        mfai_rows.append({"run": run, "scores": scores, "explanation": explanation,
                          "features": v3_input_features(run)})
    evidence_routes = {item.id: compatibility_matrix(item) for item in evidence}
    tools_for_evidence = {
        item.id: [route["name"] for route in evidence_routes[item.id] if route["compatible"]]
        for item in evidence
    }
    try:
        stored_summary = json.loads(investigation.combined_summary_json or "{}")
    except (TypeError, json.JSONDecodeError):
        stored_summary = {}
    # Older and limited-access investigations can legitimately contain only a
    # bounded summary.  The view model supplies safe, database-backed defaults
    # without rewriting or overstating the persisted investigation record.
    summary = {
        "target_application": stored_summary.get("target_application") or investigation.application_name,
        "incident_time_range": stored_summary.get("incident_time_range") or ["Not recorded", "Not recorded"],
        "evidence_integrity": stored_summary.get("evidence_integrity") or {
            "verified": sum(1 for item in evidence if item.integrity_status == "Verified"),
            "total": len(evidence),
        },
        "deterministic_findings": stored_summary.get("deterministic_findings") or [],
        "mfai_predictions": stored_summary.get("mfai_predictions") or [],
        **stored_summary,
    }
    tool_result_count = db.session.scalar(db.select(db.func.count(ForensicToolRun.id)).where(
        ForensicToolRun.case_id == case_id,
        ForensicToolRun.status.in_(("Completed", "Completed With Warnings", "Ready", "Desktop Review Required")),
    )) or 0
    tool_states = {str(item.get("status", "")).upper() for item in json.loads(
        investigation.tool_status_json or "{}"
    ).values()}
    if tool_result_count and evidence:
        forensic_readiness = "READY" if tool_states and tool_states <= {
            "COMPLETED", "COMPLETED WITH WARNINGS", "READY", "DESKTOP REVIEW REQUIRED",
            "NEEDS EVIDENCE", "NO COMPATIBLE EVIDENCE",
        } else "PARTIAL"
    elif evidence or tool_states & {"COMPLETED", "COMPLETED WITH WARNINGS", "READY", "DESKTOP REVIEW REQUIRED"}:
        forensic_readiness = "PARTIAL"
    else:
        forensic_readiness = "NOT READY"
    report = db.session.get(ReportGenerationRun, investigation.report_run_id) if investigation.report_run_id else None
    report_status = (
        "VERIFIED" if report and report.pdf_integrity_status == "Verified" else
        "GENERATED" if report else
        "READY" if investigation.analysis_status in {"COMPLETED", "COMPLETED_WITH_WARNINGS"}
        and investigation.human_review_state != "PENDING" else
        "NOT GENERATED"
    )
    report_metrics = {
        "status": report_status,
        "evidence_count": len(evidence),
        "timeline_count": len(events),
        "timeline_readiness": "READY" if timeline else "NOT READY",
        "ai_readiness": "READY" if detection or mfai else "NOT READY",
        "finding_count": len(findings),
        "mfai_count": len(mfai),
        "forensic_result_count": int(tool_result_count),
        "forensic_readiness": forensic_readiness,
        "human_review": investigation.human_review_state.replace("_", " "),
    }
    return {
        "evidence": evidence, "events": events, "timeline": timeline, "findings": findings,
        "mfai_runs": mfai, "mfai_rows": mfai_rows,
        "tool_statuses": json.loads(investigation.tool_status_json or "{}"),
        "tools_for_evidence": tools_for_evidence,
        "evidence_routes": evidence_routes,
        "forensic_correlation": correlation_summary(case_id),
        "summary": summary, "report": report, "report_metrics": report_metrics,
        "mfai_state": mfai_availability(),
    }
