"""Read-only structured metadata extraction."""

import json
from pathlib import Path
from flask import current_app

from .base import ForensicToolAdapter, ToolExecutionError, ToolResult


class ExifToolAdapter(ForensicToolAdapter):
    tool_id = "exiftool"
    timeout_seconds = 60
    def configured_path(self): return Path(current_app.config["EXIFTOOL_PATH"]).resolve()
    def version_arguments(self): return ["-ver"]

    def execute(self, evidence_path, workspace, options=None):
        self.validate_input(evidence_path)
        process = self.run_fixed([str(self.configured_path()), "-j", "-G", "-n", str(evidence_path)], timeout=self.timeout_seconds, cwd=workspace)
        if process.returncode:
            raise ToolExecutionError((process.stderr.decode("utf-8", "replace") or "ExifTool analysis failed.")[:1000])
        records = json.loads(process.stdout.decode("utf-8", "replace") or "[]")
        safe_records = [{key: value for key, value in row.items() if key != "SourceFile"} for row in records]
        payload = json.dumps(safe_records, indent=2, ensure_ascii=False).encode("utf-8")
        return ToolResult(f"Extracted {len(safe_records[0]) if safe_records else 0} metadata field(s) in read-only mode.", safe_records, payload, process.stderr.decode("utf-8", "replace"))
