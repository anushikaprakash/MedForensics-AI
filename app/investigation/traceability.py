"""Non-destructive provenance validation for case-scoped forensic records."""

from __future__ import annotations

from app.extensions import db
from app.models import (
    AIAnalysisRun,
    AIReferenceLink,
    Claim,
    Evidence,
    FindingEventLink,
    ForensicFinding,
    ForensicToolRun,
    MFAIAnalysisRun,
    NormalizedEvent,
    ReportGenerationRun,
    ReportReferenceLink,
    TimelineEntry,
    VerificationRecordLink,
    VerificationRun,
)


REFERENCE_MODELS = {
    "Evidence": Evidence,
    "Normalized Event": NormalizedEvent,
    "Event": NormalizedEvent,
    "Timeline Entry": TimelineEntry,
    "Forensic Finding": ForensicFinding,
    "Finding": ForensicFinding,
    "Claim": Claim,
    "AI Analysis": AIAnalysisRun,
    "MFAI Analysis": MFAIAnalysisRun,
    "Forensic Tool Run": ForensicToolRun,
    "Report": ReportGenerationRun,
}


def record_case_id(record) -> int | None:
    if record is None:
        return None
    if hasattr(record, "case_id"):
        return record.case_id
    return None


def _validate_reference(reference_type: str, reference_id: int, case_id: int):
    model = REFERENCE_MODELS.get(reference_type)
    if model is None:
        return "warning", f"Unsupported reference type {reference_type}."
    record = db.session.get(model, reference_id)
    if record is None:
        return "broken", f"Missing {reference_type} record {reference_id}."
    if record_case_id(record) != case_id:
        return "cross_case", f"{reference_type} record {reference_id} belongs to another case."
    return "valid", None


def verify_traceability(case_id: int | None = None) -> dict:
    """Check provenance links and report warnings; never mutate or repair records."""

    checked = valid = broken = cross_case = 0
    warnings: list[dict] = []

    def check(status: str, message: str | None, *, record: str, case: int | None):
        nonlocal checked, valid, broken, cross_case
        checked += 1
        if status == "valid":
            valid += 1
            return
        if status == "broken":
            broken += 1
        elif status == "cross_case":
            cross_case += 1
        warnings.append({"status": status, "record": record, "case_id": case, "message": message})

    event_statement = db.select(NormalizedEvent)
    if case_id is not None:
        event_statement = event_statement.where(NormalizedEvent.case_id == case_id)
    for event in db.session.scalars(event_statement).all():
        evidence = db.session.get(Evidence, event.evidence_id)
        if evidence is None:
            check("broken", "Event has no source Evidence record.", record=event.event_number, case=event.case_id)
        elif evidence.case_id != event.case_id:
            check("cross_case", "Event and Evidence belong to different cases.", record=event.event_number, case=event.case_id)
        else:
            check("valid", None, record=event.event_number, case=event.case_id)

    timeline_statement = db.select(TimelineEntry)
    if case_id is not None:
        timeline_statement = timeline_statement.where(TimelineEntry.case_id == case_id)
    for entry in db.session.scalars(timeline_statement).all():
        event = db.session.get(NormalizedEvent, entry.normalized_event_id)
        run_case = entry.timeline_run.case_id if entry.timeline_run else None
        if event is None or entry.timeline_run is None:
            check("broken", "Timeline entry has a missing event or run.", record=f"TE-{entry.id}", case=entry.case_id)
        elif event.case_id != entry.case_id or run_case != entry.case_id:
            check("cross_case", "Timeline entry, event, and run do not share a case.", record=f"TE-{entry.id}", case=entry.case_id)
        else:
            check("valid", None, record=f"TE-{entry.id}", case=entry.case_id)

    finding_links = db.select(FindingEventLink).join(ForensicFinding)
    if case_id is not None:
        finding_links = finding_links.where(ForensicFinding.case_id == case_id)
    for link in db.session.scalars(finding_links).all():
        finding, event = link.finding, link.normalized_event
        if finding is None or event is None:
            check("broken", "Finding link has a missing finding or event.", record=f"FindingLink-{link.id}", case=case_id)
        elif finding.case_id != event.case_id:
            check("cross_case", "Finding supports itself with an event from another case.", record=finding.finding_number, case=finding.case_id)
        else:
            check("valid", None, record=finding.finding_number, case=finding.case_id)

    verification_links = db.select(VerificationRecordLink).join(VerificationRun)
    if case_id is not None:
        verification_links = verification_links.where(VerificationRun.case_id == case_id)
    for link in db.session.scalars(verification_links).all():
        run = link.verification_run
        status, message = _validate_reference(link.reference_type, link.reference_id, run.case_id)
        check(status, message, record=run.run_reference, case=run.case_id)

    ai_links = db.select(AIReferenceLink).join(AIReferenceLink.insight).join(AIAnalysisRun)
    if case_id is not None:
        ai_links = ai_links.where(AIAnalysisRun.case_id == case_id)
    for link in db.session.scalars(ai_links).all():
        run = link.insight.analysis_run
        status, message = _validate_reference(link.reference_type, link.reference_id, run.case_id)
        check(status, message, record=run.run_reference, case=run.case_id)

    report_links = db.select(ReportReferenceLink).join(ReportGenerationRun)
    if case_id is not None:
        report_links = report_links.where(ReportGenerationRun.case_id == case_id)
    for link in db.session.scalars(report_links).all():
        run = link.report_run
        status, message = _validate_reference(link.reference_type, link.reference_id, run.case_id)
        check(status, message, record=run.run_reference, case=run.case_id)

    from app.digital_twin.models import TelemetryRecord
    telemetry_statement = db.select(TelemetryRecord)
    for record in db.session.scalars(telemetry_statement).all():
        origin_case = (
            record.session.case_id
            if record.session is not None
            else record.edge_device.assigned_case_id if record.edge_device is not None else None
        )
        if case_id is not None and origin_case != case_id:
            continue
        if origin_case is None:
            check("broken", "Telemetry has no case-bearing synthetic origin.", record=record.event_identifier, case=None)
            continue
        for label, target in (("Evidence", record.evidence), ("Normalized Event", record.normalized_event)):
            if target is None:
                if record.ingestion_status == "Ingested":
                    check("broken", f"Ingested telemetry is missing its {label} link.", record=record.event_identifier, case=origin_case)
                else:
                    check("valid", None, record=record.event_identifier, case=origin_case)
            elif target.case_id != origin_case:
                check("cross_case", f"Telemetry {label} belongs to another case.", record=record.event_identifier, case=origin_case)
            else:
                check("valid", None, record=record.event_identifier, case=origin_case)

    return {
        "case_id": case_id,
        "records_checked": checked,
        "valid_links": valid,
        "broken_links": broken,
        "cross_case_violations": cross_case,
        "warning_count": len(warnings),
        "warnings": warnings,
        "status": "PASS" if broken == 0 and cross_case == 0 else "FAIL",
    }
