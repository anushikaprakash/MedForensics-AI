"""Read-only structured metadata extraction."""

import json
import shutil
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
        # A byte-identical workspace copy lets ExifTool emit an unchanged raw JSON
        # result without disclosing the protected evidence-storage path.
        local_name = f"metadata-input{evidence_path.suffix.lower()}"
        local_copy = workspace / local_name
        shutil.copyfile(evidence_path, local_copy)
        try:
            process = self.run_fixed(
                [str(self.configured_path()), "-j", "-G", "-n", local_name],
                timeout=self.timeout_seconds, cwd=workspace,
            )
            if process.returncode:
                raise ToolExecutionError((process.stderr.decode("utf-8", "replace") or "ExifTool analysis failed.")[:1000])
            records = json.loads(process.stdout.decode("utf-8", "replace") or "[]")
            return ToolResult(
                f"Extracted {len(records[0]) if records else 0} metadata field(s) in read-only mode.",
                records, process.stdout, process.stderr.decode("utf-8", "replace"),
            )
        finally:
            local_copy.unlink(missing_ok=True)
