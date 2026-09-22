"""Read-only final Phase 3 acceptance snapshot."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app
from app.evidence.services import evidence_path, sha256_file
from app.extensions import db
from app.forensic_tools.registry import registry
from app.forensic_tools.services import artifact_path
from app.models import Case, ForensicToolRun, ReportGenerationRun
from app.reports.services import run_dir


def main():
    app = create_app()
    with app.app_context():
        availability = registry().availability()
        runs = db.session.scalars(db.select(ForensicToolRun).where(
            ForensicToolRun.run_reference.in_((
                "FTR-2026-000001", "FTR-2026-000002", "FTR-2026-000003",
                "FTR-2026-000004", "FTR-2026-000005", "FTR-2026-000006",
                "FTR-2026-000007",
            ))
        ).order_by(ForensicToolRun.id)).all()
        run_rows = []
        for run in runs:
            current_source_hash = sha256_file(evidence_path(run.evidence))
            run_rows.append({
                "reference": run.run_reference, "case": run.case.case_number,
                "evidence": run.evidence.evidence_number, "tool": run.tool_id,
                "version": run.tool_version, "status": run.status,
                "actual_execution": run.actual_execution,
                "source_hash_verified": current_source_hash == run.input_sha256 == run.post_run_sha256,
                "result_count": run.result_count,
                "artifacts": [{
                    "reference": artifact.artifact_reference,
                    "sha256": artifact.sha256_hash,
                    "hash_verified": artifact_path(artifact).is_file()
                        and sha256_file(artifact_path(artifact)) == artifact.sha256_hash,
                } for artifact in run.artifacts],
            })
        reports = []
        for reference in ("RP-2026-0021", "RP-2026-0022"):
            report = db.session.scalar(db.select(ReportGenerationRun).where(
                ReportGenerationRun.run_reference == reference
            ))
            if report:
                pdf = run_dir(report) / (report.pdf_filename or "report.pdf")
                reports.append({"reference": reference, "status": report.status,
                                "integrity_status": report.pdf_integrity_status,
                                "sha256": report.pdf_sha256_hash,
                                "hash_verified": pdf.is_file() and sha256_file(pdf) == report.pdf_sha256_hash})
        revision = db.session.execute(db.text("SELECT version_num FROM alembic_version")).scalar_one()
        quick_check = db.session.execute(db.text("PRAGMA quick_check")).scalar_one()
        foreign_keys = db.session.execute(db.text("PRAGMA foreign_key_check")).all()
        print(json.dumps({
            "tools": {key: {"detected": value.detected, "version": value.version,
                            "invocation": value.invocation_type, "validation": value.detail}
                      for key, value in availability.items()},
            "runs": run_rows,
            "reports": reports,
            "database": {"revision": revision, "quick_check": quick_check,
                         "foreign_key_violations": len(foreign_keys)},
            "all_original_hashes_verified": all(item["source_hash_verified"] for item in run_rows),
            "all_derived_hashes_verified": all(
                artifact["hash_verified"] for item in run_rows for artifact in item["artifacts"]
            ),
        }, indent=2))


if __name__ == "__main__":
    main()
