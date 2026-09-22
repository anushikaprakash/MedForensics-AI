"""Persist the final real CLI-tool and Wireshark companion acceptance records."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from werkzeug.datastructures import FileStorage

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app
from app.evidence.services import evidence_path, sha256_file, store_evidence_file
from app.extensions import db
from app.forensic_tools.services import execute_cli, launch_wireshark
from app.models import Case, Evidence, ForensicToolRun, User
from app.reports.services import create_configuration, generate_report, verify_pdf


FIXTURES = ROOT / "sample_data" / "phase3_forensic_tools"
CASE_REFERENCE = "MF-2026-0018"


def ensure_evidence(case, operator, filename, evidence_type):
    evidence = db.session.scalar(db.select(Evidence).where(
        Evidence.case_id == case.id,
        Evidence.original_filename == filename,
        Evidence.source_system == "MedForensics Phase 3 safe fixture",
    ))
    if evidence is not None:
        return evidence
    source = FIXTURES / filename
    mime = "image/png" if source.suffix == ".png" else "application/vnd.tcpdump.pcap" if source.suffix == ".pcap" else "text/plain"
    with source.open("rb") as stream:
        return store_evidence_file(
            case.id,
            FileStorage(stream=stream, filename=filename, content_type=mime),
            {"original_filename": filename, "file_extension": source.suffix,
             "mime_type": mime, "file_size": source.stat().st_size},
            {"evidence_type": evidence_type, "source_system": "MedForensics Phase 3 safe fixture",
             "description": "Safe synthetic Phase 3 acceptance fixture.",
             "uploaded_by": operator.username, "notes": "No patient data, credentials, or live malware."},
        )


def completed_run(evidence, tool_id):
    return db.session.scalar(db.select(ForensicToolRun).where(
        ForensicToolRun.evidence_id == evidence.id,
        ForensicToolRun.tool_id == tool_id,
        ForensicToolRun.status.in_(("Completed", "Completed With Warnings")),
    ).order_by(ForensicToolRun.id.desc()))


def main():
    app = create_app()
    with app.app_context():
        case = db.session.scalar(db.select(Case).where(Case.case_number == CASE_REFERENCE))
        operator = db.session.scalar(db.select(User).where(User.role == "Administrator", User.is_active.is_(True)).order_by(User.id))
        if case is None or operator is None:
            raise SystemExit("Acceptance case or administrator is unavailable.")
        pcap = ensure_evidence(case, operator, "synthetic_network.pcap", "Packet Capture")
        marker = ensure_evidence(case, operator, "yara_marker.txt", "Other")
        clean = ensure_evidence(case, operator, "yara_clean.txt", "Other")
        metadata = ensure_evidence(case, operator, "synthetic_metadata.png", "Media or Document")

        runs = {}
        runs["tshark"] = completed_run(pcap, "tshark") or execute_cli(pcap, "tshark", operator)
        runs["yara_hit"] = completed_run(marker, "yara") or execute_cli(marker, "yara", operator)
        runs["yara_clean"] = completed_run(clean, "yara") or execute_cli(clean, "yara", operator)
        runs["exiftool"] = completed_run(metadata, "exiftool") or execute_cli(metadata, "exiftool", operator)
        runs["wireshark"] = completed_run(pcap, "wireshark") or launch_wireshark(pcap, operator)

        for label, run in runs.items():
            if run.status not in {"Completed", "Completed With Warnings"}:
                raise SystemExit(f"{label} acceptance failed: {run.error_summary or run.status}")
            if sha256_file(evidence_path(run.evidence)) != run.input_sha256 or run.post_run_sha256 != run.input_sha256:
                raise SystemExit(f"{label} source-evidence integrity mismatch.")

        report = generate_report(case, create_configuration(case, {
            "report_title": "Phase 3 Final Multi-Tool Acceptance",
            "report_type": "Full Forensic Investigation Report",
            "include_ai_assistance": False,
        }))
        if verify_pdf(report) != "Verified":
            raise SystemExit("Final multi-tool report integrity verification failed.")
        print(json.dumps({
            label: {"run": run.run_reference, "status": run.status, "version": run.tool_version,
                    "results": run.result_count, "source_hash": run.input_sha256,
                    "post_hash": run.post_run_sha256,
                    "artifacts": [{"reference": artifact.artifact_reference,
                                   "sha256": artifact.sha256_hash} for artifact in run.artifacts]}
            for label, run in runs.items()
        } | {"report": {"reference": report.run_reference,
                         "pdf_sha256": report.pdf_sha256_hash,
                         "integrity": report.pdf_integrity_status}}, indent=2))


if __name__ == "__main__":
    main()
