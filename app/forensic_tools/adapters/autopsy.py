"""Human-in-the-loop Autopsy desktop bridge; no fictional headless API."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from flask import current_app

from .base import ForensicToolAdapter, ToolAvailability, ToolResult, ToolValidationError


class AutopsyAdapter(ForensicToolAdapter):
    tool_id = "autopsy"
    invocation_type = "Desktop Bridge"

    def configured_path(self):
        return Path(current_app.config["AUTOPSY_PATH"]).resolve()

    def detect(self):
        path = self.configured_path()
        version = current_app.config.get("AUTOPSY_VERSION")
        if path.is_file():
            return ToolAvailability(self.tool_id, True, version, path, "Verified Windows installation", self.invocation_type)
        return ToolAvailability(self.tool_id, False, None, path, "Executable not found", self.invocation_type)

    def execute(self, evidence_path, workspace, options=None):
        raise ToolValidationError("Autopsy analysis is investigator-driven. Prepare a handoff, analyze in Autopsy, then import its real export.")

    def parse_export(self, export_path: Path, *, expected_case_reference: str | None = None) -> ToolResult:
        suffix = export_path.suffix.lower()
        raw_bytes = export_path.read_bytes()
        if expected_case_reference and expected_case_reference.encode("utf-8") not in raw_bytes:
            raise ToolValidationError("The Autopsy export does not identify the expected case reference.")
        if suffix == ".csv":
            with export_path.open("r", encoding="utf-8-sig", newline="") as stream:
                records = [dict(row) for row in csv.DictReader(stream)]
        elif suffix == ".json":
            value = json.loads(export_path.read_text(encoding="utf-8"))
            records = value if isinstance(value, list) else [value]
        elif suffix in {".txt", ".html", ".xml"}:
            records = [{"text": export_path.read_text(encoding="utf-8", errors="replace")[:20000]}]
        else:
            raise ToolValidationError("Import an Autopsy CSV, JSON, TXT, HTML, or XML export.")
        return ToolResult(f"Imported {len(records)} Autopsy export record(s).", records[:1000], raw_bytes)
