"""Import and verify the investigator-attested real Autopsy 4.23.1 HTML export."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from werkzeug.datastructures import FileStorage

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app
from app.evidence.services import evidence_path, sha256_file
from app.extensions import db
from app.forensic_tools.services import artifact_path, import_autopsy_result
from app.models import ForensicToolRun, ReportReferenceLink, User
from app.reports.services import create_configuration, generate_report, run_dir, verify_pdf


RUN_REFERENCE = "FTR-2026-000002"
CASE_REFERENCE = "MF-2026-0018"
EXPECTED_SOURCE_SHA256 = "02a7039db16f4b22f89d74321e4e7a87c3dfb86f6bdde7b5c76d823f66a42a7e"
AUTOPSY_REPORT = Path(
    r"C:\Users\Anushika Prakash\OneDrive\Documents\Design-Thinking-main\frontend\dashboard\MF-2026-0018\Reports\MF-2026-0018 HTML Report 09-21-2026-14-38-09\report.html"
)


def main() -> None:
    if not AUTOPSY_REPORT.is_file():
        raise SystemExit("The investigator-supplied Autopsy report path does not exist.")
    report_bytes = AUTOPSY_REPORT.read_bytes()
    if b"Autopsy Forensic Report" not in report_bytes or CASE_REFERENCE.encode() not in report_bytes:
        raise SystemExit("The supplied HTML does not identify the expected Autopsy case.")

    app = create_app()
    with app.app_context():
        run = db.session.scalar(
            db.select(ForensicToolRun).where(ForensicToolRun.run_reference == RUN_REFERENCE)
        )
        if run is None or run.tool_id != "autopsy" or run.case.case_number != CASE_REFERENCE:
            raise SystemExit("The pending Autopsy run/case association does not match the acceptance record.")
        source_hash = sha256_file(evidence_path(run.evidence))
        if source_hash != EXPECTED_SOURCE_SHA256 or source_hash != run.input_sha256:
            raise SystemExit("Original evidence integrity mismatch; import stopped.")
        operator = db.session.get(User, run.operator_user_id)
        if operator is None:
            raise SystemExit("The original Autopsy run operator is unavailable.")

        if run.status in {"Awaiting External Analysis", "Awaiting Import"}:
            with AUTOPSY_REPORT.open("rb") as stream:
                upload = FileStorage(stream=stream, filename=AUTOPSY_REPORT.name, content_type="text/html")
                run = import_autopsy_result(run, upload, operator, analysis_attested=True)
        if run.status != "Completed" or not run.actual_execution:
            raise SystemExit(f"Autopsy run did not complete: {run.status}")

        derived = next((item for item in run.artifacts if item.artifact_type == "Autopsy Export"), None)
        if derived is None or sha256_file(artifact_path(derived)) != derived.sha256_hash:
            raise SystemExit("Imported Autopsy derived-artifact integrity verification failed.")
        if sha256_file(evidence_path(run.evidence)) != EXPECTED_SOURCE_SHA256:
            raise SystemExit("Original evidence changed during Autopsy result import.")

        final_report = generate_report(
            run.case,
            create_configuration(
                run.case,
                {
                    "report_title": "Phase 3 Final Real Forensic Tool Acceptance",
                    "report_type": "Full Forensic Investigation Report",
                    "include_ai_assistance": False,
                },
            ),
        )
        report_json = (run_dir(final_report) / "report.json").read_text(encoding="utf-8")
        if run.run_reference not in report_json or derived.sha256_hash not in report_json:
            raise SystemExit("Final MedForensics report does not contain the Autopsy provenance reference.")
        report_integrity = verify_pdf(final_report)
        if report_integrity != "Verified":
            raise SystemExit(f"Final report integrity verification returned {report_integrity}.")
        linked = db.session.scalar(
            db.select(ReportReferenceLink).where(
                ReportReferenceLink.report_run_id == final_report.id,
                ReportReferenceLink.reference_type == "Forensic Tool Run",
                ReportReferenceLink.reference_id == run.id,
            )
        )
        if linked is None:
            raise SystemExit("Final report lacks the database provenance link to the Autopsy run.")

        print(json.dumps({
            "case": run.case.case_number,
            "evidence": run.evidence.evidence_number,
            "run": run.run_reference,
            "status": run.status,
            "source_tool": run.tool_name,
            "tool_version": run.tool_version,
            "source_sha256": source_hash,
            "post_run_sha256": run.post_run_sha256,
            "derived_artifact": derived.artifact_reference,
            "derived_filename": derived.storage_filename,
            "derived_size": derived.file_size,
            "derived_sha256": derived.sha256_hash,
            "derived_hash_verified": True,
            "operator": run.operator_snapshot,
            "completed_at": run.completed_at.isoformat() if run.completed_at else None,
            "custody_events": [event.action for event in run.custody_events],
            "final_report": final_report.run_reference,
            "final_report_pdf_sha256": final_report.pdf_sha256_hash,
            "final_report_integrity": report_integrity,
            "report_database_provenance_link": linked.reference_label,
        }, indent=2))


if __name__ == "__main__":
    main()
