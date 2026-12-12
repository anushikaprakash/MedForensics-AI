"""Run one real local Meridian -> MedForensics acceptance investigation."""

import json
from pathlib import Path
import sys

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
load_dotenv()

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.investigation.connected import (  # noqa: E402
    analyze_application, create_connected_investigation, generate_final_report,
    generate_meridian_demo, save_review,
)
from app.models import User  # noqa: E402


def main():
    app = create_app()
    with app.app_context():
        actor = db.session.scalar(db.select(User).where(
            User.role == "Administrator", User.is_active.is_(True)
        ).order_by(User.id))
        if actor is None:
            raise SystemExit("No active Administrator account is available.")
        investigation = create_connected_investigation({
            "investigation_title": "Meridian Authentication Incident — Connected Workflow Demo",
            "application_name": "Meridian Digital Hospital",
            "application_url": "http://127.0.0.1:5088",
            "connection_type": "CONNECTED_APPLICATION",
        }, actor)
        source = generate_meridian_demo(investigation, actor)
        analysis = analyze_application(investigation, actor)
        save_review(
            investigation, "SUPPORTED",
            "Persisted synthetic connector evidence supports the bounded authentication-activity assessment; no real hospital compromise is claimed.",
            actor,
        )
        report = generate_final_report(investigation, actor)
        payload = {
            "source_run_id": source.get("run"),
            "investigation_id": investigation.investigation_reference,
            "investigation_database_id": investigation.id,
            "case_id": investigation.case.case_number,
            "evidence_ids": [item.evidence_number for item in investigation.case.evidence_items],
            "mfai_run_ids": [],
            "mfai_completed": analysis["mfai_completed"],
            "forensic_tool_runs": {
                key: value.get("run_reference") for key, value in analysis["tools"].items()
                if value.get("run_reference")
            },
            "forensic_tool_statuses": {key: value["status"] for key, value in analysis["tools"].items()},
            "report_id": report.run_reference,
            "report_sha256": report.pdf_sha256_hash,
            "report_integrity": report.pdf_integrity_status,
            "workspace_url": f"http://127.0.0.1:5077/investigations/{investigation.id}",
        }
        from app.models import DetectionRun, MFAIAnalysisRun, NormalizedEvent, TimelineRun
        payload["mfai_run_ids"] = list(db.session.scalars(db.select(MFAIAnalysisRun.run_reference).where(
            MFAIAnalysisRun.case_id == investigation.case_id).order_by(MFAIAnalysisRun.id)).all())
        payload["evidence_count"] = len(payload["evidence_ids"])
        payload["normalized_event_count"] = db.session.scalar(db.select(db.func.count(NormalizedEvent.id)).where(
            NormalizedEvent.case_id == investigation.case_id)) or 0
        payload["timeline_ids"] = list(db.session.scalars(db.select(TimelineRun.run_reference).where(
            TimelineRun.case_id == investigation.case_id).order_by(TimelineRun.id)).all())
        payload["detection_run_ids"] = list(db.session.scalars(db.select(DetectionRun.run_reference).where(
            DetectionRun.case_id == investigation.case_id).order_by(DetectionRun.id)).all())
        payload["combined_assessment_created"] = bool(investigation.assessment_text)
        payload["human_review_state"] = investigation.human_review_state
        print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
