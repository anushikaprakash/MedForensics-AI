"""Read-only final integrity sample for original evidence used by forensic tools."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from app import create_app
from app.extensions import db
from app.models import ForensicToolRun


def run() -> dict:
    app = create_app(); wanted = ("autopsy", "volatility3", "tshark", "wireshark", "yara", "exiftool")
    rows = []
    with app.app_context():
        for tool_id in wanted:
            item = db.session.scalar(db.select(ForensicToolRun).where(ForensicToolRun.tool_id == tool_id).order_by(ForensicToolRun.completed_at.desc(), ForensicToolRun.id.desc()))
            if item is None:
                rows.append({"tool_id": tool_id, "status": "NO STORED RUN"}); continue
            evidence = item.evidence; path = Path(app.config["UPLOAD_FOLDER"]) / evidence.stored_filename
            actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
            rows.append({"tool_id": tool_id, "run_reference": item.run_reference, "evidence_number": evidence.evidence_number, "stored_original_exists": path.is_file(), "expected_sha256": evidence.sha256_hash, "actual_sha256": actual, "unchanged": actual == evidence.sha256_hash})
    result = {"scope": "representative original evidence only; derived artifacts excluded", "samples": rows, "all_available_samples_unchanged": all(row.get("unchanged", True) for row in rows)}
    output = Path("reports/phase5-evidence-integrity.json"); output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"); return result


if __name__ == "__main__": print(json.dumps(run(), sort_keys=True))
