"""Strict adapter contract: fixed executables and adapter-owned arguments only."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from app.forensic_tools.constants import EVIDENCE_COMPATIBILITY


VERSION_PATTERN = re.compile(r"\b\d+(?:\.\d+){1,3}\b")


@dataclass(frozen=True)
class ToolAvailability:
    tool_id: str
    detected: bool
    version: str | None
    executable: Path | None
    detail: str
    invocation_type: str


@dataclass(frozen=True)
class ToolResult:
    summary: str
    records: list[dict]
    stdout: bytes
    stderr: str = ""
    warning: str | None = None


class ToolValidationError(ValueError):
    pass


class ToolExecutionError(RuntimeError):
    pass


class ForensicToolAdapter:
    tool_id = ""
    invocation_type = "CLI"
    timeout_seconds = 60

    def configured_path(self) -> Path | None:
        raise NotImplementedError

    def version_arguments(self) -> list[str]:
        return ["--version"]

    def detect(self) -> ToolAvailability:
        executable = self.configured_path()
        if executable is None or not executable.is_file():
            return ToolAvailability(self.tool_id, False, None, executable, "Executable not found", self.invocation_type)
        try:
            process = subprocess.run(
                [str(executable), *self.version_arguments()], capture_output=True,
                text=True, timeout=15, check=False, shell=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            combined = (process.stdout + "\n" + process.stderr).strip()
            match = VERSION_PATTERN.search(combined)
            version = match.group(0) if match else None
            detail = "Verified" if process.returncode == 0 and version else "Executable present; version probe incomplete"
            return ToolAvailability(self.tool_id, True, version, executable, detail, self.invocation_type)
        except (OSError, subprocess.SubprocessError) as exc:
            return ToolAvailability(self.tool_id, True, None, executable, f"Version probe failed: {type(exc).__name__}", self.invocation_type)

    def supports(self, evidence_path: Path) -> bool:
        supported = EVIDENCE_COMPATIBILITY[self.tool_id]
        return supported is None or evidence_path.suffix.lower() in supported

    def validate_input(self, evidence_path: Path) -> None:
        if not evidence_path.is_file():
            raise ToolValidationError("The preserved evidence file is unavailable.")
        if not self.supports(evidence_path):
            raise ToolValidationError(f"{self.tool_id} does not support this evidence type.")

    def execute(self, evidence_path: Path, workspace: Path, options: dict | None = None) -> ToolResult:
        raise NotImplementedError

    @staticmethod
    def run_fixed(command: list[str], *, timeout: int, cwd: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
        try:
            return subprocess.run(
                command, cwd=str(cwd) if cwd else None, env=env, capture_output=True,
                timeout=timeout, check=False, shell=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise ToolExecutionError(f"Tool timed out after {timeout} seconds.") from exc
        except OSError as exc:
            raise ToolExecutionError(f"Tool could not be started: {type(exc).__name__}.") from exc
