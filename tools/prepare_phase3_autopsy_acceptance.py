"""Prepare the real human-in-the-loop Autopsy Phase 3 acceptance run."""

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
from app.evidence.services import evidence_path, store_evidence_file
from app.extensions import db
from app.forensic_tools.services import artifact_path, prepare_autopsy
from app.models import Case, Evidence, ForensicToolRun, User


SOURCE = ROOT / "sample_data" / "phase3_forensic_tools" / "autopsy_file_system" / "incident_note.txt"
CASE_TITLE = "Phase 3 Real Autopsy Acceptance"


def main() -> None:
    if not SOURCE.is_file():
        raise SystemExit("Synthetic Autopsy logical-file fixture is missing.")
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
                hospital_name="Synthetic Forensic Test Laboratory",
                incident_type="Other",
                description="Controlled benign logical-file analysis in installed Autopsy 4.23.1.",
                status="Under Investigation",
                priority="Low",
                investigator_name=operator.display_name,
                is_research_case=True,
            )
            db.session.flush()
        evidence = db.session.scalar(
            db.select(Evidence).where(
                Evidence.case_id == case.id,
                Evidence.original_filename == "incident_note.txt",
                Evidence.source_system == "MedForensics Phase 3 synthetic Autopsy fixture",
            )
        )
        if evidence is None:
            with SOURCE.open("rb") as stream:
                evidence = store_evidence_file(
                    case.id,
                    FileStorage(stream=stream, filename=SOURCE.name, content_type="text/plain"),
                    {
                        "original_filename": SOURCE.name,
                        "file_extension": SOURCE.suffix,
                        "mime_type": "text/plain",
                        "file_size": SOURCE.stat().st_size,
                    },
                    {
                        "evidence_type": "File System or Disk Image",
                        "source_system": "MedForensics Phase 3 synthetic Autopsy fixture",
                        "description": "Benign logical file containing only fictional incident metadata.",
                        "uploaded_by": operator.username,
                        "notes": "Synthetic only; prepared for the real Autopsy desktop bridge acceptance.",
                    },
                )
        run = db.session.scalar(
            db.select(ForensicToolRun).where(
                ForensicToolRun.evidence_id == evidence.id,
                ForensicToolRun.tool_id == "autopsy",
                ForensicToolRun.status.in_(("Awaiting External Analysis", "Awaiting Import")),
            ).order_by(ForensicToolRun.id.desc())
        )
        if run is None:
            run = prepare_autopsy(evidence, operator)
        print(json.dumps({
            "case": case.case_number,
            "case_title": case.title,
            "evidence": evidence.evidence_number,
            "source_path": str(evidence_path(evidence)),
            "source_sha256": evidence.sha256_hash,
            "run": run.run_reference,
            "run_id": run.id,
            "status": run.status,
            "handoff_manifest": str(artifact_path(run.artifacts[0])),
            "accepted_exports": ["CSV", "JSON", "TXT", "HTML", "XML"],
        }, indent=2))


if __name__ == "__main__":
    main()
