"""Managed-rule YARA scanning with no investigator-supplied flags."""

import json
from pathlib import Path
from flask import current_app

from .base import ForensicToolAdapter, ToolExecutionError, ToolResult


class YaraAdapter(ForensicToolAdapter):
    tool_id = "yara"
    timeout_seconds = 60
    def configured_path(self): return Path(current_app.config["YARA_PATH"]).resolve()

    def execute(self, evidence_path, workspace, options=None):
        self.validate_input(evidence_path)
        rules = Path(current_app.config["YARA_RULES_PATH"]).resolve()
        if not rules.is_file():
            raise ToolExecutionError("The administrator-managed YARA ruleset is unavailable.")
        process = self.run_fixed([str(self.configured_path()), "-w", "-s", str(rules), str(evidence_path)], timeout=self.timeout_seconds, cwd=workspace)
        text = process.stdout.decode("utf-8", "replace")
        if process.returncode not in (0, 1):
            raise ToolExecutionError((process.stderr.decode("utf-8", "replace") or "YARA scan failed.")[:1000])
        records = []
        for line in text.splitlines():
            if line and not line.startswith("0x"):
                records.append({"rule": line.split(maxsplit=1)[0], "result": "match"})
        payload = json.dumps({"matches": records, "match_count": len(records)}, indent=2).encode()
        return ToolResult(f"YARA completed with {len(records)} managed-rule match(es).", records, payload, process.stderr.decode("utf-8", "replace"))
