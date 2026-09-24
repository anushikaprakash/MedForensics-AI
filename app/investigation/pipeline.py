"""Thin orchestration over the existing deterministic forensic services."""

from app.detection.services import DetectionServiceError, run_detection
from app.evidence.services import verify_evidence_integrity
from app.extensions import db
from app.parsers import PARSERS
from app.models import Evidence, ParsingRun
from app.security.audit import record_event
from app.services.parsing_service import ParsingServiceError, parse_evidence
from app.timeline.services import TimelineServiceError, build_timeline


def _stage(status="Pending", **values):
    return {"status": status, **values}


def _audit(action, outcome, case, actor, details):
    record_event(
        action, "Forensic Pipeline", outcome, user=actor, case_id=case.id,
        target_type="Case", target_id=case.id, target_reference=case.case_number,
        details=details,
    )


def run_forensic_pipeline(case, actor=None):
    """Verify, parse pending evidence, build timeline, then run rules.

    Existing successful parsing runs are reused because preserved bytes are
    re-verified first. Timeline and detection remain versioned existing runs.
    Claims are deliberately human-initiated and are never created here.
    """
    result = {
        "case_id": case.id, "case_number": case.case_number, "status": "Running",
        "integrity": _stage(), "parsing": _stage(), "timeline": _stage(),
        "detection": _stage(), "claim_review": _stage("Human initiated"),
    }
    evidence = db.session.scalars(
        db.select(Evidence).where(Evidence.case_id == case.id).order_by(Evidence.id)
    ).all()
    _audit("Forensic pipeline started", "Success", case, actor, {"evidence_count": len(evidence)})
    if not evidence:
        result["status"] = "Failed"
        result["integrity"] = _stage("Failed", error="The case has no evidence.")
        _audit("Forensic pipeline failed", "Failed", case, actor, {"stage": "integrity", "reason": "no evidence"})
        return result

    invalid = []
    for item in evidence:
        try:
            status = verify_evidence_integrity(item, getattr(actor, "display_name", None))
        except (OSError, ValueError):
            status = "Missing"
        if status != "Verified":
            invalid.append({"evidence_number": item.evidence_number, "status": status})
    result["integrity"] = _stage(
        "Completed" if not invalid else "Failed", verified=len(evidence) - len(invalid),
        failed=len(invalid), invalid=invalid,
    )
    if invalid:
        result["status"] = "Failed"
        _audit("Evidence integrity prevented analysis", "Failed", case, actor,
               {"invalid_evidence": invalid})
        return result

    completed_ids = set(db.session.scalars(
        db.select(ParsingRun.evidence_id).where(
            ParsingRun.evidence_id.in_([item.id for item in evidence]),
            ParsingRun.status.in_(("Completed", "Completed With Warnings")),
        )
    ).all())
    parseable = [item for item in evidence if item.file_extension.lower() in PARSERS]
    parse_counts = {"requested": len(parseable), "skipped_non_log": len(evidence)-len(parseable), "completed": 0, "reused": 0,
                    "failed": 0, "parsed_records": 0, "errors": []}
    for item in parseable:
        if item.id in completed_ids:
            latest = db.session.scalar(
                db.select(ParsingRun).where(
                    ParsingRun.evidence_id == item.id,
                    ParsingRun.status.in_(("Completed", "Completed With Warnings")),
                ).order_by(ParsingRun.completed_at.desc(), ParsingRun.id.desc())
            )
            parse_counts["reused"] += 1
            parse_counts["parsed_records"] += latest.parsed_records
            continue
        try:
            run = parse_evidence(item, actor)
            parse_counts["completed"] += 1
            parse_counts["parsed_records"] += run.parsed_records
        except (ParsingServiceError, ValueError, OSError) as error:
            parse_counts["failed"] += 1
            parse_counts["errors"].append({"evidence_number": item.evidence_number,
                                             "error": str(error)[:300]})
    result["parsing"] = _stage(
        "Completed" if not parse_counts["failed"] else "Failed", **parse_counts
    )
    _audit("Forensic evidence parsing completed",
           "Success" if not parse_counts["failed"] else "Failed", case, actor,
           {key: value for key, value in parse_counts.items() if key != "errors"} |
           ({"failed_evidence": [row["evidence_number"] for row in parse_counts["errors"]]}
            if parse_counts["errors"] else {}))
    if parse_counts["failed"]:
        result["status"] = "Failed"
        return result

    try:
        timeline = build_timeline(case)
        result["timeline"] = _stage(
            "Completed With Warnings" if timeline.warning_count else "Completed",
            run_reference=timeline.run_reference, events=timeline.total_events,
            warnings=timeline.warning_count,
        )
        _audit("Forensic timeline generated", "Success", case, actor,
               {"run_reference": timeline.run_reference, "events": timeline.total_events,
                "warnings": timeline.warning_count})
    except TimelineServiceError as error:
        result["status"] = "Failed"
        result["timeline"] = _stage("Failed", error=str(error))
        _audit("Forensic pipeline failed", "Failed", case, actor,
               {"stage": "timeline", "reason": type(error).__name__})
        return result

    try:
        detection = run_detection(case)
        result["detection"] = _stage(
            "Completed With Warnings" if detection.warning_count else "Completed",
            run_reference=detection.run_reference, events_analyzed=detection.events_analyzed,
            rules=detection.total_rules, rules_triggered=detection.rules_triggered,
            findings=detection.findings_created, warnings=detection.warning_count,
        )
        _audit("Deterministic forensic analysis completed", "Success", case, actor,
               {"run_reference": detection.run_reference,
                "events_analyzed": detection.events_analyzed,
                "rules_triggered": detection.rules_triggered,
                "findings": detection.findings_created})
    except DetectionServiceError as error:
        result["status"] = "Failed"
        result["detection"] = _stage("Failed", error=str(error))
        _audit("Forensic pipeline failed", "Failed", case, actor,
               {"stage": "detection", "reason": type(error).__name__})
        return result

    result["status"] = "Completed"
    _audit("Forensic pipeline completed", "Success", case, actor,
           {"timeline": result["timeline"]["run_reference"],
            "detection": result["detection"]["run_reference"],
            "findings": result["detection"]["findings"]})
    return result
