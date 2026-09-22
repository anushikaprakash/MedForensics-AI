"""Read-only packet analysis and explicitly separate Wireshark desktop handoff."""

import json
from pathlib import Path
from flask import current_app

from .base import ForensicToolAdapter, ToolResult, ToolExecutionError, ToolValidationError


class TSharkAdapter(ForensicToolAdapter):
    tool_id = "tshark"
    timeout_seconds = 120

    def configured_path(self): return Path(current_app.config["TSHARK_PATH"]).resolve()

    def execute(self, evidence_path, workspace, options=None):
        self.validate_input(evidence_path)
        process = self.run_fixed(
            [str(self.configured_path()), "-n", "-r", str(evidence_path), "-T", "json"],
            timeout=self.timeout_seconds, cwd=workspace,
        )
        if process.returncode:
            raise ToolExecutionError((process.stderr.decode("utf-8", "replace") or "TShark analysis failed.")[:1000])
        records = json.loads(process.stdout.decode("utf-8", "replace") or "[]")
        compact = []
        protocols = {}
        for packet in records[:1000]:
            layers = packet.get("_source", {}).get("layers", {})
            frame = layers.get("frame", {})
            proto = frame.get("frame.protocols", "unknown")
            protocols[proto] = protocols.get(proto, 0) + 1
            compact.append({"number": frame.get("frame.number"), "time": frame.get("frame.time"), "protocols": proto, "length": frame.get("frame.len")})
        return ToolResult(f"Decoded {len(records)} packet(s) across {len(protocols)} protocol stacks.", compact, process.stdout, process.stderr.decode("utf-8", "replace"))


class WiresharkAdapter(ForensicToolAdapter):
    tool_id = "wireshark"
    invocation_type = "Desktop Companion"
    def configured_path(self): return Path(current_app.config["WIRESHARK_PATH"]).resolve()
    def execute(self, evidence_path, workspace, options=None):
        raise ToolValidationError("Wireshark is an optional investigator-driven desktop companion; TShark supplies captured CLI results.")
