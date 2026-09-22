"""Guarded, idempotent synthetic Meridian demonstration setup."""

from pathlib import Path

from flask import current_app
from werkzeug.datastructures import FileStorage

from .cases.services import create_case
from .extensions import db
from .models import (
    AIAnalysisRun,
    Case,
    CaseAssignment,
    Claim,
    Evidence,
    ParsingRun,
    ReportGenerationRun,
    User,
)


DEMO_TITLE = "Meridian Care Hospital Ransomware Investigation"
DEMO_MARKER = "[MEDFORENSICS_SYNTHETIC_DEMO_V1]"
REPORT_TITLE = "Meridian Care Hospital Synthetic Ransomware Investigation"
DEMO_FILES = (
    ("authentication_logs.csv", "Authentication Log", "Meridian Identity Gateway", "text/csv"),
    ("firewall_logs.csv", "Firewall Log", "Meridian Perimeter Firewall", "text/csv"),
    ("network_logs.csv", "Network Log", "Meridian Network Monitor", "text/csv"),
    ("ehr_access_logs.json", "EHR Access Log", "Meridian Synthetic EHR", "application/json"),
    ("hospital_server.log", "Hospital Server Log", "Meridian Hospital Servers", "text/plain"),
    ("medical_device.log", "Medical Device Log", "Meridian Device Manager", "text/plain"),
    ("incident_response_notes.txt", "Incident Note", "Meridian Response Team", "text/plain"),
)


def ensure_demo_allowed() -> None:
    if current_app.config.get("ENVIRONMENT_NAME") not in {"development", "testing"}:
        raise RuntimeError("Synthetic demo setup is restricted to development or testing environments.")


def _sample_root() -> Path:
    return Path(current_app.root_path).parent / "sample_data" / "meridian_v1"


def _case() -> tuple[Case, bool]:
    case = db.session.scalar(db.select(Case).where(Case.title == DEMO_TITLE))
    if case:
        if DEMO_MARKER not in (case.description or ""):
            raise RuntimeError("A non-demo case already uses the reserved Meridian demo title.")
        return case, False
    case = create_case(
        title=DEMO_TITLE,
        hospital_name="Meridian Care Hospital (Synthetic)",
        incident_type="Ransomware",
        description=(
            f"{DEMO_MARKER} Fully fictional ransomware investigation for controlled academic "
            "demonstration. No real hospital, patient, employee, credential, or PHI is used."
        ),
        status="Under Investigation",
        priority="Critical",
        investigator_name="Demo Investigator",
    )
    db.session.commit()
    return case, True


def _assign(case: Case, investigator: User | None) -> bool:
    if investigator is None:
        return False
    assignment = db.session.scalar(
        db.select(CaseAssignment).where(
            CaseAssignment.case_id == case.id,
            CaseAssignment.user_id == investigator.id,
        )
    )
    if assignment:
        if not assignment.is_active or assignment.access_level != "Owner":
            assignment.is_active = True
            assignment.access_level = "Owner"
            db.session.commit()
        return False
    db.session.add(CaseAssignment(
        case_id=case.id,
        user_id=investigator.id,
        access_level="Owner",
        assigned_by_id=investigator.id,
    ))
    db.session.commit()
    return True


def _upload_evidence(case: Case) -> int:
    from .evidence.services import store_evidence_file
    from .evidence.validators import validate_upload

    created = 0
    root = _sample_root()
    for filename, evidence_type, source_system, mimetype in DEMO_FILES:
        exists = db.session.scalar(
            db.select(Evidence).where(
                Evidence.case_id == case.id,
                Evidence.original_filename == filename,
            )
        )
        if exists:
            continue
        source = root / filename
        if not source.is_file():
            raise RuntimeError(f"Synthetic demo source is missing: {filename}")
        with source.open("rb") as stream:
            upload = FileStorage(stream=stream, filename=filename, content_type=mimetype)
            metadata = validate_upload(upload, int(current_app.config["MAX_CONTENT_LENGTH"]))
            store_evidence_file(
                case.id,
                upload,
                metadata,
                {
                    "evidence_type": evidence_type,
                    "source_system": source_system,
                    "description": "Synthetic Meridian v1 demonstration evidence.",
                    "uploaded_by": "Demo Investigator",
                    "notes": f"{DEMO_MARKER} Fictional content only; no PHI.",
                },
            )
        created += 1
    return created


def _complete_workflow(case: Case, with_fake_ai: bool) -> dict:
    from .ai_assistant.provider import FakeAIProvider
    from .ai_assistant.services import run_ai
    from .claims.services import create_claim, review_run, run_verification
    from .detection.services import latest_successful_run as latest_detection_run
    from .detection.services import run_detection
    from .reports.services import create_configuration, generate_report, verify_pdf
    from .services.parsing_service import parse_evidence
    from .timeline.services import build_timeline, latest_successful_run as latest_timeline_run

    evidence_items = db.session.scalars(
        db.select(Evidence).where(Evidence.case_id == case.id).order_by(Evidence.id)
    ).all()
    parsed = 0
    for item in evidence_items:
        existing = db.session.scalar(
            db.select(ParsingRun).where(
                ParsingRun.evidence_id == item.id,
                ParsingRun.status.in_(("Completed", "Completed With Warnings")),
            )
        )
        if not existing:
            parse_evidence(item)
            parsed += 1

    timeline = latest_timeline_run(case.id) or build_timeline(case)
    detection = latest_detection_run(case.id) or run_detection(case)

    ai_created = False
    if with_fake_ai:
        existing_ai = db.session.scalar(
            db.select(AIAnalysisRun).where(
                AIAnalysisRun.case_id == case.id,
                AIAnalysisRun.task_type == "Case Brief",
                AIAnalysisRun.status.in_(("Completed", "Completed With Warnings")),
            )
        )
        if not existing_ai:
            run_ai(case, "Case Brief", FakeAIProvider())
            ai_created = True

    from .models import NormalizedEvent
    device_event = db.session.scalar(
        db.select(NormalizedEvent).where(
            NormalizedEvent.case_id == case.id,
            NormalizedEvent.device_id == "SIM-PUMP-004",
            NormalizedEvent.event_action == "config_change",
        )
    )
    if not device_event:
        raise RuntimeError("The synthetic medical-device event was not parsed as expected.")

    claim_specs = (
        (f"Event {device_event.event_number} occurred at 2026-07-15T10:55:00Z.", "Timeline"),
        ("Device SIM-PUMP-004 at 192.168.10.99 was observed.", "Medical Device"),
        (f"Event {device_event.event_number} records device SIM-PUMP-999.", "Medical Device"),
        ("Device SIM-UNKNOWN-999 at 10.44.99.8 was observed.", "Medical Device"),
        ("A specific person intentionally caused the incident.", "Incident Attribution"),
    )
    claim_results = {}
    for text, claim_type in claim_specs:
        claim = db.session.scalar(
            db.select(Claim).where(
                Claim.case_id == case.id,
                Claim.normalized_claim_text == text.lower(),
            )
        )
        if not claim:
            claim = create_claim(case, text, claim_type, "Demo Investigator", "Synthetic v1 demonstration")
        run = claim.verification_runs[0] if claim.verification_runs else run_verification(claim, "Demo Investigator")
        if not run.reviews:
            review_run(
                run,
                "Agree With System",
                "Demo Investigator",
                "Synthetic demonstration review; conclusion remains limited to recorded evidence.",
                run.system_result,
            )
        claim_results[run.system_result] = claim_results.get(run.system_result, 0) + 1

    report = db.session.scalar(
        db.select(ReportGenerationRun).where(
            ReportGenerationRun.case_id == case.id,
            ReportGenerationRun.report_title == REPORT_TITLE,
            ReportGenerationRun.status.in_(("Completed", "Completed With Warnings")),
        ).order_by(ReportGenerationRun.report_version.desc(), ReportGenerationRun.id.desc())
    )
    if report:
        from .reports.snapshot import is_stale as report_is_stale
        if report_is_stale(report):
            report = None
    report_created = False
    if not report:
        configuration = create_configuration(case, {
            "report_title": REPORT_TITLE,
            "report_type": "Full Forensic Investigation Report",
            "purpose": "Controlled academic demonstration using synthetic evidence only.",
            "prepared_for": "Academic Project Demonstration",
            "prepared_by": "Project Investigator",
            "organization_name": "MedForensics AI",
            "include_ai_assistance": with_fake_ai,
        })
        report = generate_report(case, configuration)
        verify_pdf(report)
        report_created = True

    return {
        "parsed": parsed,
        "timeline": timeline.run_reference,
        "detection": detection.run_reference,
        "findings": detection.findings_created,
        "ai_created": ai_created,
        "claim_results": claim_results,
        "report": report.run_reference,
        "report_created": report_created,
    }


def setup_demo(investigator: User | None = None, complete: bool = False, with_fake_ai: bool = False) -> dict:
    """Create the demo input records and optionally derive the complete workflow."""

    ensure_demo_allowed()
    if with_fake_ai and not complete:
        raise RuntimeError("--with-fake-ai requires --complete.")
    case, case_created = _case()
    assigned = _assign(case, investigator)
    evidence_created = _upload_evidence(case)
    result = {
        "case": case,
        "case_created": case_created,
        "assigned": assigned,
        "evidence_created": evidence_created,
        "complete": None,
    }
    if complete:
        result["complete"] = _complete_workflow(case, with_fake_ai)
    return result
