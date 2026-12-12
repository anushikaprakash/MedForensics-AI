"""Create and verify one fresh professor-demo investigation in the live database."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import sys

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app
from app.extensions import db
from app.investigation.connected import (
    analyze_application,
    create_connected_investigation,
    generate_final_report,
    save_review,
)
from app.models import ConnectedInvestigation, Evidence, MFAIAnalysisRun, MFAISequenceRun, NormalizedEvent, TimelineRun, User, utc_now
from app.reports.services import run_dir, verify_pdf
from app.reports.snapshot import is_stale


def _classes(case_id: int, evidence_id: int) -> list[str]:
    return sorted(set(db.session.scalars(
        db.select(MFAIAnalysisRun.predicted_class).where(
            MFAIAnalysisRun.case_id == case_id,
            MFAIAnalysisRun.evidence_id == evidence_id,
            MFAIAnalysisRun.status == "Completed",
        )
    ).all()))


def main() -> dict:
    app = create_app()
    with app.app_context():
        actor = db.session.scalar(db.select(User).where(
            User.is_active.is_(True), User.role.in_(("Administrator", "Investigator"))
        ).order_by(User.role, User.id))
        if actor is None:
            raise RuntimeError("No active Administrator or Investigator account exists.")
        investigation = db.session.scalar(db.select(ConnectedInvestigation).where(
            ConnectedInvestigation.application_url == "http://127.0.0.1:3000",
            ConnectedInvestigation.analysis_status.in_(("COMPLETED", "COMPLETED_WITH_WARNINGS")),
            ConnectedInvestigation.report_run_id.is_not(None),
        ).order_by(ConnectedInvestigation.id.desc()))
        if investigation is None:
            investigation = create_connected_investigation({
                "investigation_title": "Authorized Application Validation",
                "application_name": "External Validation Source",
                "application_url": "http://127.0.0.1:3000",
                "connection_type": "CONNECTED_APPLICATION",
            }, actor)
            analysis = analyze_application(investigation, actor)
            save_review(
                investigation,
                "INCONCLUSIVE",
                "The live external-validation workflow completed and the persisted model output was reviewed. "
                "MFAI remains advisory; this review does not claim malicious intent or clinical impact.",
                actor,
            )
            report = generate_final_report(investigation, actor)
        else:
            save_review(
                investigation,
                investigation.human_review_state,
                investigation.human_review_note,
                actor,
            )
            report = investigation.report_run
            if report is None or is_stale(report):
                report = generate_final_report(investigation, actor)
            analysis = {"raw_event_count": len(db.session.scalars(db.select(NormalizedEvent).where(
                NormalizedEvent.case_id == investigation.case_id
            )).all())}
        verify_pdf(report)
        pdf_path = run_dir(report) / (report.pdf_filename or "report.pdf")
        pdf_bytes = pdf_path.read_bytes()

        with app.test_client() as client:
            with client.session_transaction() as session:
                session["_user_id"] = str(actor.id)
                session["_fresh"] = True
                session["session_version"] = actor.session_version
                session["last_activity"] = utc_now().timestamp()
            response = client.get(f"/reports/{report.id}/download/pdf")
            if response.status_code != 200 or response.mimetype != "application/pdf":
                raise RuntimeError(f"Report download failed with HTTP {response.status_code}.")
            downloaded_hash = sha256(response.data).hexdigest()

        evidence = db.session.scalars(db.select(Evidence).where(
            Evidence.case_id == investigation.case_id
        ).order_by(Evidence.id)).all()
        events = db.session.scalars(db.select(NormalizedEvent).where(
            NormalizedEvent.case_id == investigation.case_id
        ).order_by(NormalizedEvent.event_timestamp, NormalizedEvent.id)).all()
        sequences = db.session.scalars(db.select(MFAISequenceRun).where(
            MFAISequenceRun.case_id == investigation.case_id,
            MFAISequenceRun.status == "Completed",
        ).order_by(MFAISequenceRun.event_count, MFAISequenceRun.id)).all()
        if len(evidence) != 2 or len(sequences) < 2:
            raise RuntimeError("Expected two source sessions and two sequence-analysis stages.")
        normal_sequence = sequences[0]
        combined_sequence = sequences[-1]
        timeline = db.session.scalar(db.select(TimelineRun).where(
            TimelineRun.case_id == investigation.case_id, TimelineRun.is_current.is_(True)
        ))
        summary = json.loads(investigation.combined_summary_json or "{}")
        tools = json.loads(investigation.tool_status_json or "{}")
        result = {
            "investigation_id": investigation.investigation_reference,
            "investigation_database_id": investigation.id,
            "case_id": investigation.case.case_number,
            "case_database_id": investigation.case_id,
            "connector": investigation.connector_provider,
            "connection_status": investigation.connection_status,
            "collection_method": summary.get("collection_method"),
            "raw_events": analysis["raw_event_count"],
            "normalized_events": len(events),
            "evidence_count": len(evidence),
            "evidence": [{"id": item.evidence_number, "sha256": item.sha256_hash, "integrity": item.integrity_status} for item in evidence],
            "timeline_id": timeline.run_reference if timeline else None,
            "normal_control": {
                "event_count": summary.get("normal_control_event_count"),
                "mfai_event_results": _classes(investigation.case_id, evidence[0].id),
                "sequence_id": normal_sequence.run_reference,
                "sequence_result": normal_sequence.predicted_class,
                "correlation": normal_sequence.correlation_state,
            },
            "suspicious_control": {
                "event_count": summary.get("suspicious_control_event_count"),
                "mfai_event_results": _classes(investigation.case_id, evidence[1].id),
                "sequence_id": combined_sequence.run_reference,
                "sequence_result": combined_sequence.predicted_class,
                "correlation": combined_sequence.correlation_state,
                "correlated_event_count": combined_sequence.event_count,
            },
            "model_hash": combined_sequence.model_hash,
            "correlation_hash": json.loads(combined_sequence.entities_json)["correlation_logic_hash"],
            "tools": tools,
            "human_review": investigation.human_review_state,
            "report_id": report.run_reference,
            "pdf_path": str(pdf_path.resolve()),
            "pdf_page_count": report.total_pages,
            "pdf_size": len(pdf_bytes),
            "pdf_sha256": report.pdf_sha256_hash,
            "pdf_verification": report.pdf_integrity_status,
            "downloaded_hash": downloaded_hash,
            "downloaded_hash_match": downloaded_hash == report.pdf_sha256_hash,
        }
        if not (
            pdf_bytes.startswith(b"%PDF-") and report.total_pages > 0
            and report.pdf_integrity_status == "Verified"
            and result["downloaded_hash_match"]
        ):
            raise RuntimeError("Final PDF signature, page count, or SHA-256 verification failed.")
        return result


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, sort_keys=True))
