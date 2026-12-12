"""Prepare the two persisted local professor-demo records without changing MFAI v3.

This is an operator utility, not an application route.  It uses the same
Meridian export, package validation, evidence ingestion, parsing, timeline,
detection, MFAI, forensic-tool, and report services used by the web UI.
"""

from __future__ import annotations

from io import BytesIO
import json

from dotenv import load_dotenv

load_dotenv()

from app import create_app
from app.cases.services import create_case
from app.digital_twin.models import SimulationSession
from app.digital_twin.package_export import build_evidence_package
from app.detection.services import run_detection
from app.evidence.meridian_import import import_package_to_case, validate_package
from app.extensions import db
from app.forensic_tools.services import execute_cli
from app.mfai.services import analyze_event, availability, v3_input_features
from app.models import (
    CaseAssignment,
    DetectionRun,
    Evidence,
    FindingEventLink,
    ForensicFinding,
    ForensicToolRun,
    MFAIAnalysisRun,
    MeridianPackageImport,
    NormalizedEvent,
    ReportGenerationRun,
    User,
    utc_now,
)
from app.reports.services import create_configuration, generate_report, verify_pdf
from app.reports.snapshot import is_stale
from app.security.audit import record_event
from app.services.parsing_service import parse_evidence
from app.timeline.services import build_timeline
from meridian_app import create_meridian_app


NORMAL_REFERENCE = "SIM-2026-0010"
ATTACK_REFERENCE = "SIM-2026-0011"


def _export_meridian_packages():
    """Read the two source runs from Meridian's independent database."""
    application = create_meridian_app()
    packages = {}
    with application.app_context():
        for reference in (NORMAL_REFERENCE, ATTACK_REFERENCE):
            run = db.session.scalar(
                db.select(SimulationSession).where(
                    SimulationSession.session_reference == reference,
                    SimulationSession.status == "Completed",
                )
            )
            if run is None:
                raise RuntimeError(f"Completed Meridian run {reference} was not found.")
            packages[reference] = build_evidence_package(run)[0]
    return packages


def _case_for_package(reference: str, content: bytes, user: User):
    existing = db.session.scalar(
        db.select(MeridianPackageImport)
        .where(
            MeridianPackageImport.source_run_reference == reference,
            MeridianPackageImport.status == "COMPLETE",
        )
        .order_by(MeridianPackageImport.id.desc())
    )
    if existing is not None:
        return existing.case, existing

    label = "normal-control" if reference == NORMAL_REFERENCE else "authentication-attack"
    case = create_case(
        title=f"Meridian {label} investigation — {reference}",
        hospital_name="Meridian Care Hospital (Synthetic)",
        incident_type="Other" if reference == NORMAL_REFERENCE else "Unauthorized Access",
        description=(
            f"Controlled synthetic Meridian run {reference}, imported through the portable "
            "evidence-package boundary for the local professor demonstration."
        ),
        status="Under Investigation",
        priority="Medium" if reference == NORMAL_REFERENCE else "High",
        investigator_name=user.display_name,
        is_research_case=True,
        origin="Meridian",
    )
    db.session.flush()
    db.session.add(
        CaseAssignment(
            case_id=case.id,
            user_id=user.id,
            access_level="Owner",
            assigned_by_id=user.id,
        )
    )
    db.session.commit()

    validated = validate_package(BytesIO(content))
    result = import_package_to_case(validated, case, user)
    if result["status"] != "COMPLETE":
        raise RuntimeError(f"Meridian import for {reference} ended as {result['status']}.")
    package = db.session.get(MeridianPackageImport, result["import_id"])
    return case, package


def _process_case(case, user: User):
    evidence_items = db.session.scalars(
        db.select(Evidence).where(Evidence.case_id == case.id).order_by(Evidence.id)
    ).all()
    if not evidence_items:
        raise RuntimeError(f"{case.case_number} has no imported evidence.")

    for evidence in evidence_items:
        event_count = db.session.scalar(
            db.select(db.func.count(NormalizedEvent.id)).where(
                NormalizedEvent.evidence_id == evidence.id
            )
        )
        if not event_count:
            parse_evidence(evidence, user)

    timeline = build_timeline(case)
    detection = run_detection(case)
    events = db.session.scalars(
        db.select(NormalizedEvent)
        .where(
            NormalizedEvent.case_id == case.id,
            NormalizedEvent.event_timestamp.is_not(None),
        )
        .order_by(NormalizedEvent.event_timestamp, NormalizedEvent.id)
    ).all()
    if not events:
        raise RuntimeError(f"{case.case_number} has no timestamped normalized events.")

    finding = db.session.scalar(
        db.select(ForensicFinding)
        .where(
            ForensicFinding.detection_run_id == detection.id,
            ForensicFinding.category == "Authentication",
        )
        .order_by(ForensicFinding.id.desc())
    )
    if finding is None:
        finding = db.session.scalar(
            db.select(ForensicFinding)
            .where(ForensicFinding.detection_run_id == detection.id)
            .order_by(ForensicFinding.id.desc())
        )

    authentication = [
        item
        for item in events
        if item.event_category == "Authentication"
        or "auth" in (item.source_system or "").lower()
        or "login" in (item.event_action or "").lower()
    ]
    linked_events = []
    if finding is not None:
        linked_events = [
            link.normalized_event
            for link in db.session.scalars(
                db.select(FindingEventLink)
                .where(FindingEventLink.finding_id == finding.id)
                .order_by(FindingEventLink.id)
            ).all()
        ]
    selected = (linked_events or authentication or events)[-1]
    result = analyze_event(selected)
    if not result:
        raise RuntimeError("MFAI-Core v3 did not return a result.")
    mfai = db.session.get(MFAIAnalysisRun, result["id"])
    mfai.operator_user_id = user.id
    mfai.operator_snapshot = user.username
    mfai.review_state = "INCONCLUSIVE"
    mfai.review_note = (
        "Professor-demo review: treat this local model output as investigator support; "
        "compare it with the preserved evidence, rule finding, and tool result."
    )
    mfai.reviewed_by_user_id = user.id
    mfai.reviewer_snapshot = user.username
    mfai.reviewed_at = utc_now()
    db.session.commit()
    record_event(
        "MFAI v3 analysis reviewed",
        "MFAI Analysis",
        "Success",
        user=user,
        case_id=case.id,
        target_type="MFAI Analysis Run",
        target_id=mfai.id,
        target_reference=mfai.run_reference,
        details={"review_state": mfai.review_state, "event": selected.event_number},
    )

    return evidence_items, timeline, detection, finding, mfai


def _attack_outputs(case, evidence_items, user: User):
    tool = db.session.scalar(
        db.select(ForensicToolRun)
        .where(
            ForensicToolRun.case_id == case.id,
            ForensicToolRun.tool_id == "yara",
            ForensicToolRun.status.in_(("Completed", "Completed With Warnings")),
            ForensicToolRun.actual_execution.is_(True),
        )
        .order_by(ForensicToolRun.id.desc())
    )
    if tool is None:
        source = next(
            (item for item in evidence_items if item.file_extension.lower() in {"json", ".json", "log", ".log", "txt", ".txt"}),
            evidence_items[0],
        )
        tool = execute_cli(source, "yara", user)

    report = db.session.scalar(
        db.select(ReportGenerationRun)
        .where(
            ReportGenerationRun.case_id == case.id,
            ReportGenerationRun.status.in_(("Completed", "Completed With Warnings")),
            ReportGenerationRun.pdf_integrity_status == "Verified",
        )
        .order_by(ReportGenerationRun.id.desc())
    )
    if report is None or is_stale(report):
        configuration = create_configuration(
            case,
            {
                "report_title": f"{case.case_number} — Final Verified Investigation Report",
                "report_type": "Full Forensic Investigation Report",
                "purpose": "Local professor demonstration of the complete synthetic-to-report forensic workflow.",
                "prepared_for": "Academic evaluation",
                "prepared_by": user.display_name,
                "organization_name": "MedForensics AI",
                "include_executive_summary": True,
                "include_case_information": True,
                "include_evidence_inventory": True,
                "include_chain_of_custody": True,
                "include_event_summary": True,
                "include_timeline": True,
                "include_findings": True,
                "include_claim_verification": True,
                "include_investigator_notes": True,
                "include_ai_assistance": False,
                "include_mfai_assistance": True,
                "include_evidence_gaps": True,
                "include_recommendations": True,
                "include_appendices": True,
            },
        )
        report = generate_report(case, configuration)
        verify_pdf(report)
    if report.pdf_integrity_status != "Verified" or is_stale(report):
        raise RuntimeError("Final report is not a current verified artifact.")
    return tool, report


def main():
    packages = _export_meridian_packages()
    app = create_app()
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "professor-demo"))
        if user is None or not user.is_active:
            raise RuntimeError("Active professor-demo account was not found.")
        model = availability()
        if model.get("status") != "Verified" or model.get("model_version") != "3.0.0":
            raise RuntimeError("Frozen MFAI-Core v3 bundle did not verify.")

        normal_case, normal_package = _case_for_package(NORMAL_REFERENCE, packages[NORMAL_REFERENCE], user)
        normal_evidence, normal_timeline, normal_detection, normal_finding, normal_mfai = _process_case(normal_case, user)

        attack_case, attack_package = _case_for_package(ATTACK_REFERENCE, packages[ATTACK_REFERENCE], user)
        attack_evidence, attack_timeline, attack_detection, attack_finding, attack_mfai = _process_case(attack_case, user)
        tool, report = _attack_outputs(attack_case, attack_evidence, user)

        features = v3_input_features(attack_mfai)
        output = {
            "model_hash": model["model_hash"],
            "normal": {
                "simulation": NORMAL_REFERENCE,
                "case": normal_case.case_number,
                "package": normal_package.package_id,
                "evidence_count": len(normal_evidence),
                "timeline": normal_timeline.run_reference,
                "detection": normal_detection.run_reference,
                "finding": normal_finding.finding_number if normal_finding else None,
                "mfai": normal_mfai.run_reference,
                "prediction": normal_mfai.predicted_class,
                "confidence": normal_mfai.calibrated_confidence,
            },
            "attack": {
                "simulation": ATTACK_REFERENCE,
                "case": attack_case.case_number,
                "package": attack_package.package_id,
                "evidence": attack_mfai.evidence.evidence_number,
                "evidence_count": len(attack_evidence),
                "event": attack_mfai.normalized_event.event_number,
                "timeline": attack_timeline.run_reference,
                "detection": attack_detection.run_reference,
                "finding": attack_finding.finding_number if attack_finding else None,
                "mfai": attack_mfai.run_reference,
                "prediction": attack_mfai.predicted_class,
                "confidence": attack_mfai.calibrated_confidence,
                "feature_count": features["count"],
                "tool": tool.run_reference,
                "tool_status": tool.status,
                "report": report.run_reference,
                "report_status": report.status,
                "report_integrity": report.pdf_integrity_status,
                "report_sha256": report.pdf_sha256_hash,
            },
        }
        print(json.dumps(output, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
