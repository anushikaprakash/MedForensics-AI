"""Volatility 3 adapter restricted to memory evidence and allowlisted plugins."""

import json
import os
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from flask import current_app

from .base import ForensicToolAdapter, ToolAvailability, ToolExecutionError, ToolResult, ToolValidationError


ALLOWED_PLUGINS = {"windows.info", "windows.pslist", "windows.netscan", "linux.pslist", "linux.bash", "mac.pslist"}


class VolatilityAdapter(ForensicToolAdapter):
    tool_id = "volatility3"
    timeout_seconds = 300
    def configured_path(self): return Path(current_app.config["VOLATILITY_PATH"]).resolve()

    def detect(self):
        executable = self.configured_path()
        try: package_version = version("volatility3")
        except PackageNotFoundError: package_version = None
        detected = executable.is_file() and package_version is not None
        return ToolAvailability(self.tool_id, detected, package_version, executable,
                                "Verified project environment" if detected else "Volatility 3 is unavailable",
                                self.invocation_type)

    def execute(self, evidence_path, workspace, options=None):
        self.validate_input(evidence_path)
        plugin = (options or {}).get("plugin", "windows.info")
        if plugin not in ALLOWED_PLUGINS:
            raise ToolValidationError("The selected Volatility plugin is not allowlisted.")
        env = os.environ.copy()
        cache = (Path(current_app.config["FORENSIC_WORKSPACE_ROOT"]) / "volatility-cache").resolve()
        cache.mkdir(parents=True, exist_ok=True)
        env["APPDATA"] = str(cache)
        symbols = Path(current_app.config["VOLATILITY_SYMBOLS_PATH"]).resolve()
        command = [str(self.configured_path()), "-q"]
        if symbols.is_dir():
            command.extend(["-s", str(symbols)])
        command.extend(["-r", "json", "-f", str(evidence_path), plugin])
        process = self.run_fixed(command, timeout=self.timeout_seconds, cwd=workspace, env=env)
        if process.returncode:
            raise ToolExecutionError((process.stderr.decode("utf-8", "replace") or "Volatility analysis failed.")[-1500:])
        parsed = json.loads(process.stdout.decode("utf-8", "replace") or "[]")
        records = parsed if isinstance(parsed, list) else [parsed]
        return ToolResult(f"Volatility {plugin} returned {len(records)} row(s).", records[:1000], process.stdout, process.stderr.decode("utf-8", "replace"))
