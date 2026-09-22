"""One-time, idempotent Phase 3 acceptance using official public Volatility test data.

The 512 MiB source is intentionally not bundled. Download and verify the official
Volatility Foundation v0.0.1 Linux test asset before running this script.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from werkzeug.datastructures import FileStorage

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app
from app.cases.services import create_case
from app.evidence.services import sha256_file, store_evidence_file
from app.extensions import db
from app.forensic_tools.services import execute_cli
from app.models import Case, Evidence, ForensicToolRun, User
from app.reports.services import create_configuration, generate_report


SOURCE = ROOT / "tools" / "forensic_runtime" / "volatility-test-data" / "linux-sample-1.bin"
EXPECTED_SHA256 = "8ce57b7c7b423173ce970fe8f51e7016c04ef1b4a5f73d5c5f1001d5c18780bc"
CASE_TITLE = "Phase 3 Official Volatility Acceptance"


def main() -> None:
    if not SOURCE.is_file() or sha256_file(SOURCE) != EXPECTED_SHA256:
        raise SystemExit("Official Volatility test image is absent or its decompressed SHA-256 is unexpected.")

    app = create_app()
    with app.app_context():
        operator = db.session.scalar(
            db.select(User).where(User.role == "Administrator", User.is_active.is_(True)).order_by(User.id)
        )
        if operator is None:
            raise SystemExit("No active administrator account is available for the acceptance record.")

        case = db.session.scalar(db.select(Case).where(Case.title == CASE_TITLE))
        if case is None:
            case = create_case(
                title=CASE_TITLE,
                hospital_name="Public Forensic Test Laboratory",
                incident_type="Other",
                description="Read-only analysis of the official Volatility Foundation public regression image.",
                status="Under Investigation",
                priority="Low",
                investigator_name=operator.display_name,
                is_research_case=True,
            )
            db.session.flush()

        evidence = db.session.scalar(
            db.select(Evidence).where(Evidence.case_id == case.id, Evidence.sha256_hash == EXPECTED_SHA256)
        )
        if evidence is None:
            with SOURCE.open("rb") as stream:
                evidence = store_evidence_file(
                    case.id,
                    FileStorage(stream=stream, filename="linux-sample-1.bin", content_type="application/octet-stream"),
                    {
                        "original_filename": "linux-sample-1.bin",
                        # Stored with an explicit memory-image extension so the
                        # compatibility gate does not treat arbitrary .bin files
                        # as RAM captures.
                        "file_extension": ".raw",
                        "mime_type": "application/octet-stream",
                        "file_size": SOURCE.stat().st_size,
                    },
                    {
                        "evidence_type": "Memory Image",
                        "source_system": "Volatility Foundation official public test corpus v0.0.1",
                        "description": "Public regression fixture; no healthcare or project user data.",
                        "uploaded_by": operator.username,
                        "notes": "Compressed release digest verified before decompression; analyzed read-only.",
                    },
                    audit_details="Official public regression fixture imported for controlled Phase 3 Volatility acceptance; SHA-256 recorded.",
                )

        run = db.session.scalar(
            db.select(ForensicToolRun).where(
                ForensicToolRun.evidence_id == evidence.id,
                ForensicToolRun.tool_id == "volatility3",
                ForensicToolRun.selected_operation == "linux.pslist",
                ForensicToolRun.status == "Completed",
            ).order_by(ForensicToolRun.id.desc())
        )
        if run is None:
            run = execute_cli(evidence, "volatility3", operator, {"plugin": "linux.pslist"})
        if run.status != "Completed":
            raise SystemExit(f"Volatility acceptance failed safely: {run.error_summary or run.status}")

        report = generate_report(
            case,
            create_configuration(
                case,
                {
                    "report_title": "Phase 3 Real Volatility Acceptance",
                    "report_type": "Full Forensic Investigation Report",
                    "include_ai_assistance": False,
                },
            ),
        )
        artifact = run.artifacts[0]
        print(json.dumps({
            "case": case.case_number,
            "evidence": evidence.evidence_number,
            "source_sha256": evidence.sha256_hash,
            "post_run_sha256": run.post_run_sha256,
            "run": run.run_reference,
            "tool_version": run.tool_version,
            "plugin": run.selected_operation,
            "result_count": run.result_count,
            "artifact": artifact.artifact_reference,
            "artifact_sha256": artifact.sha256_hash,
            "custody_events": len(run.custody_events),
            "report": report.run_reference,
            "report_sha256": report.pdf_sha256_hash,
        }, indent=2))


if __name__ == "__main__":
    main()
