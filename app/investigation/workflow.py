"""Deterministic workflow, readiness, health, alert, and integration projections."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone

from flask import current_app

from app.ai_assistant.services import configured as ai_configured
from app.extensions import db
from app.parsers import PARSERS
from app.models import (
    AIAnalysisRun,
    Case,
    Claim,
    ConnectedInvestigation,
    DetectionRun,
    Evidence,
    ForensicToolRun,
    ForensicFinding,
    InvestigatorVerificationReview,
    MFAIAnalysisRun,
    NormalizedEvent,
    ParsingRun,
    ReportGenerationRun,
    SecurityAuditLog,
    TimelineRun,
    VerificationRun,
)
from app.reports.snapshot import is_stale as report_is_stale
from app.security.permissions import case_scope_statement


SUCCESS = ("Completed", "Completed With Warnings")
FORENSIC_TOOLS = (
    ("autopsy", "Autopsy"),
    ("volatility3", "Volatility"),
    ("tshark", "TShark"),
    ("wireshark", "Wireshark"),
    ("yara", "YARA"),
    ("exiftool", "ExifTool"),
)


def _count(statement) -> int:
    return int(db.session.scalar(statement) or 0)


def _comparable(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _later(left: datetime | None, right: datetime | None) -> bool:
    left_value, right_value = _comparable(left), _comparable(right)
    return bool(left_value and right_value and left_value > right_value)


def _latest(model, case_id: int, *criteria, order_column=None):
    column = order_column if order_column is not None else getattr(model, "completed_at", None)
    if column is None:
        column = model.id
    return db.session.scalar(
        db.select(model)
        .where(model.case_id == case_id, *criteria)
        .order_by(column.desc(), model.id.desc())
    )


def case_workflow(case: Case) -> dict:
    """Calculate workflow state entirely from persisted case records."""

    evidence = db.session.scalars(
        db.select(Evidence).where(Evidence.case_id == case.id).order_by(Evidence.id)
    ).all()
    parseable = [item for item in evidence if item.file_extension.lower() in PARSERS]
    evidence_ids = [item.id for item in parseable]
    event_count = _count(
        db.select(db.func.count(NormalizedEvent.id)).where(NormalizedEvent.case_id == case.id)
    )
    latest_event_at = db.session.scalar(
        db.select(db.func.max(NormalizedEvent.created_at)).where(
            NormalizedEvent.case_id == case.id
        )
    )
    parsed_ids = set()
    if evidence_ids:
        parsed_ids = set(
            db.session.scalars(
                db.select(ParsingRun.evidence_id)
                .where(ParsingRun.evidence_id.in_(evidence_ids), ParsingRun.status.in_(SUCCESS))
                .distinct()
            ).all()
        )

    timeline = _latest(TimelineRun, case.id, TimelineRun.status.in_(SUCCESS))
    timeline_stale = bool(
        timeline
        and (
            timeline.total_events != event_count
            or _later(latest_event_at, timeline.completed_at)
        )
    )
    detection = _latest(DetectionRun, case.id, DetectionRun.status.in_(SUCCESS))
    detection_stale = bool(
        detection
        and (
            detection.events_analyzed != event_count
            or _later(latest_event_at, detection.completed_at)
            or (timeline and _later(timeline.completed_at, detection.completed_at))
        )
    )

    finding_count = _count(
        db.select(db.func.count(ForensicFinding.id)).where(
            ForensicFinding.case_id == case.id
        )
    )
    reviewed_findings = _count(
        db.select(db.func.count(ForensicFinding.id)).where(
            ForensicFinding.case_id == case.id,
            ForensicFinding.status != "New",
        )
    )
    claim_count = _count(db.select(db.func.count(Claim.id)).where(Claim.case_id == case.id))
    verified_claims = _count(
        db.select(db.func.count(db.distinct(VerificationRun.claim_id))).where(
            VerificationRun.case_id == case.id,
            VerificationRun.status.in_(SUCCESS),
        )
    )
    reviewed_claims = _count(
        db.select(db.func.count(db.distinct(VerificationRun.claim_id)))
        .join(
            InvestigatorVerificationReview,
            InvestigatorVerificationReview.verification_run_id == VerificationRun.id,
        )
        .where(VerificationRun.case_id == case.id)
    )
    report = _latest(ReportGenerationRun, case.id, ReportGenerationRun.status.in_(SUCCESS))
    try:
        report_stale = bool(report and report_is_stale(report))
    except Exception:
        report_stale = bool(report)

    integrity_verified = sum(item.integrity_status == "Verified" for item in evidence)
    integrity_attention = any(
        item.integrity_status in {"Mismatch", "Missing"} for item in evidence
    )

    def state(
        *, complete=False, ready=False, partial=False, attention=False, stale=False
    ) -> str:
        if attention:
            return "Needs Attention"
        if stale:
            return "Stale"
        if complete:
            return "Completed"
        if partial:
            return "In Progress"
        if ready:
            return "Ready"
        return "Not Started"

    evidence_complete = bool(evidence)
    integrity_complete = evidence_complete and integrity_verified == len(evidence)
    parsing_complete = bool(parseable) and len(parsed_ids) == len(parseable)
    timeline_complete = bool(timeline) and not timeline_stale
    detection_complete = bool(detection) and not detection_stale
    findings_complete = detection_complete and (
        finding_count == 0 or reviewed_findings == finding_count
    )
    claims_complete = claim_count > 0 and reviewed_claims == claim_count
    report_complete = bool(report) and not report_stale

    stages = [
        {"key": "case", "label": "Case created", "state": "Completed"},
        {
            "key": "evidence",
            "label": "Evidence collected",
            "state": state(complete=evidence_complete, ready=True),
        },
        {
            "key": "integrity",
            "label": "Integrity verified",
            "state": state(
                complete=integrity_complete,
                ready=evidence_complete,
                partial=bool(integrity_verified) and not integrity_complete,
                attention=integrity_attention,
            ),
        },
        {
            "key": "parsing",
            "label": "Evidence parsed",
            "state": state(
                complete=parsing_complete,
                ready=evidence_complete,
                partial=bool(parsed_ids) and not parsing_complete,
                attention=integrity_attention,
            ),
        },
        {
            "key": "events",
            "label": "Events extracted",
            "state": state(
                complete=event_count > 0,
                ready=parsing_complete,
                attention=parsing_complete and event_count == 0,
            ),
        },
        {
            "key": "timeline",
            "label": "Timeline built",
            "state": state(
                complete=timeline_complete,
                ready=event_count > 0,
                stale=timeline_stale,
            ),
        },
        {
            "key": "detection",
            "label": "Detection completed",
            "state": state(
                complete=detection_complete,
                ready=event_count > 0,
                stale=detection_stale,
            ),
        },
        {
            "key": "findings",
            "label": "Findings reviewed",
            "state": state(
                complete=findings_complete,
                ready=detection_complete,
                partial=reviewed_findings > 0 and reviewed_findings < finding_count,
            ),
        },
        {
            "key": "claims",
            "label": "Claims verified",
            "state": state(
                complete=claims_complete,
                ready=detection_complete,
                partial=(verified_claims > 0 or reviewed_claims > 0) and not claims_complete,
            ),
        },
        {
            "key": "report",
            "label": "Report generated",
            "state": state(
                complete=report_complete,
                ready=detection_complete or claims_complete,
                stale=report_stale,
            ),
        },
    ]
    for item in stages:
        item["css"] = "stage-" + item["state"].lower().replace(" ", "-")

    readiness_components = [
        ("Evidence collected", evidence_complete),
        ("Integrity verified", integrity_complete),
        ("Evidence parsed", parsing_complete),
        ("Timeline current", timeline_complete),
        ("Detection current", detection_complete),
        ("Findings reviewed", findings_complete),
        ("Claims reviewed", claims_complete),
        ("Current report available", report_complete),
    ]
    readiness = {
        "score": round(100 * sum(done for _, done in readiness_components) / len(readiness_components)),
        "components": [
            {"label": label, "complete": done} for label, done in readiness_components
        ],
        "basis": "Deterministic workflow completeness only; not AI-derived and not a confidence score.",
    }

    return {
        "stages": stages,
        "readiness": readiness,
        "evidence": evidence,
        "evidence_count": len(evidence),
        "verified_evidence_count": integrity_verified,
        "parsed_evidence_count": len(parsed_ids),
        "pending_parse_count": max(0, len(parseable) - len(parsed_ids)),
        "non_log_evidence_count": len(evidence) - len(parseable),
        "event_count": event_count,
        "timeline": timeline,
        "timeline_stale": timeline_stale,
        "detection": detection,
        "detection_stale": detection_stale,
        "finding_count": finding_count,
        "reviewed_findings": reviewed_findings,
        "claim_count": claim_count,
        "verified_claims": verified_claims,
        "reviewed_claims": reviewed_claims,
        "report": report,
        "report_stale": report_stale,
    }


def case_health(case: Case, workflow: dict | None = None) -> dict:
    workflow = workflow or case_workflow(case)
    evidence = workflow["evidence"]
    integrity = {
        status: sum(item.integrity_status == status for item in evidence)
        for status in ("Verified", "Not Checked", "Mismatch", "Missing")
    }
    ai_ready, ai_message = ai_configured()
    return {
        "integrity": integrity,
        "parsing": {
            "parsed": workflow["parsed_evidence_count"],
            "pending": workflow["pending_parse_count"],
        },
        "timeline": "Stale" if workflow["timeline_stale"] else ("Current" if workflow["timeline"] else "Not Built"),
        "detection": "Stale" if workflow["detection_stale"] else ("Current" if workflow["detection"] else "Not Run"),
        "claims": {
            "reviewed": workflow["reviewed_claims"],
            "pending": max(0, workflow["claim_count"] - workflow["reviewed_claims"]),
        },
        "report": "Stale" if workflow["report_stale"] else ("Current" if workflow["report"] else "Not Generated"),
        "ai": "Grounded Analysis Available" if ai_ready else "Disabled",
        "ai_detail": ai_message,
    }


def case_alerts(case: Case, workflow: dict | None = None) -> list[dict]:
    workflow = workflow or case_workflow(case)
    alerts: list[dict] = []
    if any(item.integrity_status == "Mismatch" for item in workflow["evidence"]):
        alerts.append({"level": "critical", "label": "Evidence integrity mismatch", "target": "evidence"})
    if workflow["pending_parse_count"]:
        alerts.append({"level": "warning", "label": f"{workflow['pending_parse_count']} evidence item(s) await parsing", "target": "parsing"})
    if workflow["timeline_stale"]:
        alerts.append({"level": "warning", "label": "Timeline is stale", "target": "timeline"})
    critical = _count(
        db.select(db.func.count(ForensicFinding.id)).where(
            ForensicFinding.case_id == case.id,
            ForensicFinding.severity == "Critical",
            ForensicFinding.status == "New",
        )
    )
    if critical:
        alerts.append({"level": "critical", "label": f"{critical} new Critical finding(s)", "target": "findings"})
    needs_evidence = _count(
        db.select(db.func.count(VerificationRun.id)).where(
            VerificationRun.case_id == case.id,
            VerificationRun.system_result.in_(("Insufficient Evidence", "Unable to Determine")),
        )
    )
    if needs_evidence:
        alerts.append({"level": "info", "label": f"{needs_evidence} verification(s) need more evidence", "target": "claims"})
    if workflow["report_stale"]:
        alerts.append({"level": "warning", "label": "Latest report is stale", "target": "report"})
    try:
        from app.edge.models import EdgeDevice
        offline = _count(
            db.select(db.func.count(EdgeDevice.id)).where(
                EdgeDevice.assigned_case_id == case.id,
                EdgeDevice.status.in_(("Offline", "Error")),
                EdgeDevice.is_enabled.is_(True),
            )
        )
        if offline:
            alerts.append({"level": "info", "label": f"{offline} synthetic edge source(s) offline", "target": "edge"})
    except Exception:
        pass
    return alerts


def engine_statuses() -> list[dict]:
    """Internal checks only; no external monitoring or invented uptime."""
    from app.security.routes import readiness_checks
    checks = {name: (status, ok) for name, status, ok in readiness_checks()}
    results = []
    for name, key in (("Database", "Database"), ("Evidence storage", "Evidence storage"),
                      ("Report storage", "Report storage"), ("Migration", "Migration revision"),
                      ("MFAI bundle", "MFAI bundle")):
        status, ok = checks[key]
        results.append({"name": name, "status": status, "healthy": ok})
    results.append({"name": "AI Assistant", "status": "Configured — not checked" if ai_configured()[0] else "Disabled / not configured", "healthy": False})
    for name in ("Evidence Parser", "Timeline Engine", "Detection Engine", "Claim Verification"):
        results.append({"name": name, "status": "Available code — not a live health probe", "healthy": False})
    return results


def dashboard_operations(authorized_ids: list[int]) -> dict:
    """Read-only projection of real persisted records for the dashboard."""
    from app.mfai.history import training_history

    history = training_history()
    result = {
        "investigation": None,
        "application": None,
        "mfai": {
            "verified": bool(history.get("verified")),
            "status": "VERIFIED" if history.get("verified") else "NEEDS ATTENTION",
            "lifecycle": "FROZEN" if history.get("verified") else "UNVERIFIED",
        },
        "tools": [
            {"id": tool_id, "name": name, "status": "NEEDS EVIDENCE"}
            for tool_id, name in FORENSIC_TOOLS
        ],
        "tool_summary": "No current routed results",
        "report": None,
    }
    if not authorized_ids:
        return result

    investigation = db.session.scalar(
        db.select(ConnectedInvestigation)
        .where(ConnectedInvestigation.case_id.in_(authorized_ids))
        .order_by(ConnectedInvestigation.updated_at.desc(), ConnectedInvestigation.id.desc())
    )
    if investigation is None:
        return result

    result["investigation"] = investigation
    result["application"] = {
        "name": investigation.application_name,
        "status": investigation.connection_status,
    }
    try:
        stored_statuses = json.loads(investigation.tool_status_json or "{}")
    except (TypeError, ValueError):
        stored_statuses = {}
    tools = []
    status_counts: dict[str, int] = {}
    for tool_id, name in FORENSIC_TOOLS:
        status = str(stored_statuses.get(tool_id, {}).get("status") or "NEEDS EVIDENCE")
        tools.append({"id": tool_id, "name": name, "status": status})
        status_counts[status] = status_counts.get(status, 0) + 1
    result["tools"] = tools
    result["tool_summary"] = " · ".join(
        f"{count} {status}" for status, count in status_counts.items()
    )
    report = investigation.report_run
    if report is None:
        report = db.session.scalar(
            db.select(ReportGenerationRun)
            .where(
                ReportGenerationRun.case_id.in_(authorized_ids),
                ReportGenerationRun.status.in_(SUCCESS),
            )
            .order_by(ReportGenerationRun.completed_at.desc(), ReportGenerationRun.id.desc())
        )
    result["report"] = report
    return result


def command_center(user) -> dict:
    from app.forensic_tools.registry import registry
    from app.mfai.services import availability as mfai_availability
    from app.monitoring.models import IncidentCandidate

    scoped = case_scope_statement(user)
    authorized_ids = list(
        db.session.scalars(scoped.with_only_columns(Case.id).order_by(None)).all()
    )
    recent_cases = db.session.scalars(
        scoped.order_by(Case.updated_at.desc(), Case.id.desc()).limit(6)
    ).all()
    if not authorized_ids:
        metrics = {key: 0 for key in (
            "active_cases", "evidence_items", "verified_evidence", "parsed_events",
            "active_findings", "important_findings", "claims_awaiting_review", "generated_reports",
        )}
        tool_health = [
            {"name": value.tool_id, "status": "Available" if value.detected and value.version else "Not ready", "healthy": bool(value.detected and value.version), "version": value.version}
            for value in registry().availability().values()
        ]
        return {"metrics": {**metrics, "open_alerts": 0}, "recent_cases": [], "case_rows": [], "recent_findings": [], "recent_incidents": [], "recent_evidence": [], "recent_activity": [], "systems": engine_statuses(), "operational_health": tool_health, "overall_health": "Needs attention" if any(not row["healthy"] for row in tool_health) else "Ready", "alerts": [], "integrations": {}, "operations": dashboard_operations([])}

    metrics = {
        "active_cases": _count(db.select(db.func.count(Case.id)).where(Case.id.in_(authorized_ids), Case.status.in_(("Open", "Under Investigation")), Case.is_archived.is_(False))),
        "evidence_items": _count(db.select(db.func.count(Evidence.id)).where(Evidence.case_id.in_(authorized_ids))),
        "verified_evidence": _count(db.select(db.func.count(Evidence.id)).where(Evidence.case_id.in_(authorized_ids), Evidence.integrity_status == "Verified")),
        "parsed_events": _count(db.select(db.func.count(NormalizedEvent.id)).where(NormalizedEvent.case_id.in_(authorized_ids))),
        "active_findings": _count(db.select(db.func.count(ForensicFinding.id)).where(ForensicFinding.case_id.in_(authorized_ids), ForensicFinding.status.notin_(("Dismissed", "Accepted")))),
        "important_findings": _count(db.select(db.func.count(ForensicFinding.id)).where(ForensicFinding.case_id.in_(authorized_ids), ForensicFinding.severity.in_(("High", "Critical")))),
        "claims_awaiting_review": _count(db.select(db.func.count(Claim.id)).where(Claim.case_id.in_(authorized_ids), Claim.status.in_(("Ready for Verification", "Verified", "Under Investigator Review")))),
        "generated_reports": _count(db.select(db.func.count(ReportGenerationRun.id)).where(ReportGenerationRun.case_id.in_(authorized_ids), ReportGenerationRun.status.in_(SUCCESS))),
    }
    unresolved_finding_count = _count(db.select(db.func.count(ForensicFinding.id)).where(
        ForensicFinding.case_id.in_(authorized_ids),
        ForensicFinding.status.in_(("New", "Under Review", "Needs More Evidence")),
    ))
    unresolved_incident_count = _count(db.select(db.func.count(IncidentCandidate.id)).where(
        IncidentCandidate.status.in_(("New", "Investigating")),
        db.or_(IncidentCandidate.case_id.is_(None), IncidentCandidate.case_id.in_(authorized_ids)),
    ))
    metrics["open_alerts"] = unresolved_finding_count + unresolved_incident_count
    recent_findings = db.session.scalars(
        db.select(ForensicFinding)
        .where(
            ForensicFinding.case_id.in_(authorized_ids),
            ForensicFinding.severity.in_(("High", "Critical")),
            ForensicFinding.status.in_(("New", "Under Review", "Needs More Evidence")),
        )
        .order_by(ForensicFinding.created_at.desc(), ForensicFinding.id.desc())
        .limit(6)
    ).all()
    recent_activity = db.session.scalars(
        db.select(SecurityAuditLog)
        .where(SecurityAuditLog.case_id.in_(authorized_ids))
        .order_by(SecurityAuditLog.created_at.desc(), SecurityAuditLog.id.desc())
        .limit(8)
    ).all()
    recent_evidence = db.session.scalars(
        db.select(Evidence).where(Evidence.case_id.in_(authorized_ids))
        .order_by(Evidence.uploaded_at.desc(), Evidence.id.desc()).limit(6)
    ).all()
    recent_incidents = db.session.scalars(
        db.select(IncidentCandidate).where(
            db.or_(IncidentCandidate.case_id.is_(None), IncidentCandidate.case_id.in_(authorized_ids)),
            IncidentCandidate.status.in_(("New", "Investigating")),
        ).order_by(IncidentCandidate.updated_at.desc(), IncidentCandidate.id.desc()).limit(6)
    ).all()
    case_rows = []
    for case in recent_cases:
        investigation = case.connected_investigation
        latest_mfai = db.session.scalar(db.select(MFAIAnalysisRun).where(
            MFAIAnalysisRun.case_id == case.id, MFAIAnalysisRun.status == "Completed"
        ).order_by(MFAIAnalysisRun.completed_at.desc(), MFAIAnalysisRun.id.desc()))
        latest_report = db.session.scalar(db.select(ReportGenerationRun).where(
            ReportGenerationRun.case_id == case.id, ReportGenerationRun.status.in_(SUCCESS)
        ).order_by(ReportGenerationRun.completed_at.desc(), ReportGenerationRun.id.desc()))
        incident = db.session.scalar(db.select(IncidentCandidate).where(
            IncidentCandidate.case_id == case.id
        ).order_by(IncidentCandidate.updated_at.desc(), IncidentCandidate.id.desc()))
        case_rows.append({"case": case, "investigation": investigation, "incident": incident,
                          "mfai": latest_mfai, "report": latest_report})

    mfai_state = mfai_availability()
    operational_health = [
        {"name": "Database", "status": "Available", "healthy": True},
        {"name": "Evidence storage", "status": engine_statuses()[1]["status"], "healthy": engine_statuses()[1]["healthy"]},
        {"name": "MFAI-Core v3", "status": mfai_state.get("status", "Unavailable"), "healthy": bool(mfai_state.get("available"))},
    ]
    for tool_id, result in registry().availability().items():
        operational_health.append({"name": dict(FORENSIC_TOOLS)[tool_id],
                                   "status": f"Available · {result.version}" if result.detected and result.version else result.detail,
                                   "healthy": bool(result.detected and result.version), "version": result.version})
    alerts = []
    for case in recent_cases[:4]:
        alerts.extend({**item, "case": case} for item in case_alerts(case))
    integrations = {}
    if current_app.config.get("DIGITAL_TWIN_ENABLED"):
        from app.digital_twin.models import IngestionBatch, SimulationSession
        twin_session = db.session.scalar(
            db.select(SimulationSession).where(SimulationSession.case_id.in_(authorized_ids))
            .order_by(SimulationSession.created_at.desc(), SimulationSession.id.desc())
        )
        integrations["digital_twin"] = {
            "session": twin_session,
            "events": twin_session.generated_event_count if twin_session else 0,
            "batches": _count(db.select(db.func.count(IngestionBatch.id)).where(IngestionBatch.session_id == twin_session.id)) if twin_session else 0,
        }
    if current_app.config.get("EDGE_ENABLED"):
        from app.digital_twin.models import IngestionBatch, TelemetryRecord
        from app.edge.models import EdgeDevice
        edge_devices = db.session.scalars(
            db.select(EdgeDevice).where(EdgeDevice.assigned_case_id.in_(authorized_ids))
        ).all()
        integrations["edge"] = {
            "total": len(edge_devices),
            "virtual": sum(item.hardware_type == "Virtual Device" for item in edge_devices),
            "physical": sum(item.hardware_type == "ESP32 Synthetic IoMT Device" for item in edge_devices),
            "last_telemetry": db.session.scalar(
                db.select(db.func.max(TelemetryRecord.gateway_received_at)).where(
                    TelemetryRecord.edge_device_id.in_([item.id for item in edge_devices] or [-1])
                )
            ),
            "batches": _count(db.select(db.func.count(IngestionBatch.id)).where(
                IngestionBatch.edge_session_id.is_not(None),
                IngestionBatch.evidence_id.in_(db.select(Evidence.id).where(Evidence.case_id.in_(authorized_ids))),
            )),
        }
    if current_app.config.get("RESEARCH_ENABLED") and user.role in {"Administrator", "Reviewer", "Auditor"}:
        from app.research.models import Experiment
        integrations["research"] = db.session.scalar(
            db.select(Experiment).order_by(Experiment.created_at.desc(), Experiment.id.desc())
        )
    return {
        "metrics": metrics,
        "recent_cases": recent_cases,
        "case_rows": case_rows,
        "recent_findings": recent_findings,
        "recent_incidents": recent_incidents,
        "recent_evidence": recent_evidence,
        "recent_activity": recent_activity,
        "systems": engine_statuses(),
        "operational_health": operational_health,
        "overall_health": "Ready" if all(item["healthy"] for item in operational_health) else "Needs attention",
        "alerts": alerts[:8],
        "integrations": integrations,
        "operations": dashboard_operations(authorized_ids),
    }
