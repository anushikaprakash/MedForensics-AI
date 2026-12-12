"""Case-scoped orchestration, integrity checks, workspaces, provenance and artifacts."""

from __future__ import annotations

import json
import mimetypes
import subprocess
from pathlib import Path

from flask import current_app
from sqlalchemy import text
from werkzeug.datastructures import FileStorage

from app.evidence.services import evidence_path, sha256_file
from app.extensions import db
from app.models import ForensicToolArtifact, ForensicToolCustodyEvent, ForensicToolRun, utc_now
from app.security.audit import record_event

from .adapters.base import ToolExecutionError, ToolValidationError
from .compatibility import compatibility
from .constants import DISPLAY_NAMES
from .registry import registry


MAX_RESULT_BYTES = 10 * 1024 * 1024
AUTOPSY_IMPORT_EXTENSIONS = {".csv", ".json", ".txt", ".html", ".xml"}


def next_reference() -> str:
    year = utc_now().year
    number = db.session.execute(text(
        "INSERT INTO forensic_tool_run_sequences(year,last_number) VALUES(:year,1) "
        "ON CONFLICT(year) DO UPDATE SET last_number=last_number+1 RETURNING last_number"
    ), {"year": year}).scalar_one()
    return f"FTR-{year}-{number:06d}"


def workspace_root() -> Path:
    root = Path(current_app.config["FORENSIC_WORKSPACE_ROOT"]).resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def run_workspace(run: ForensicToolRun) -> Path:
    root = workspace_root()
    path = (root / f"case-{run.case_id}" / run.workspace_reference).resolve()
    if not path.is_relative_to(root):
        raise ToolValidationError("Unsafe forensic workspace path.")
    path.mkdir(parents=True, exist_ok=True)
    return path


def artifact_path(artifact: ForensicToolArtifact) -> Path:
    directory = run_workspace(artifact.run)
    if Path(artifact.storage_filename).name != artifact.storage_filename:
        raise ToolValidationError("Unsafe derived-artifact path.")
    path = (directory / artifact.storage_filename).resolve()
    if not path.is_relative_to(directory):
        raise ToolValidationError("Unsafe derived-artifact path.")
    return path


def _custody(run, action, actor, detail=None):
    db.session.add(ForensicToolCustodyEvent(run=run, action=action, actor=actor[:120], detail=(detail or "")[:2000] or None))


def create_run(evidence, tool_id, user, operation=None) -> ForensicToolRun:
    adapter = registry().get(tool_id)
    availability = adapter.detect()
    source = evidence_path(evidence)
    routing = compatibility(evidence, tool_id)
    if not routing["compatible"]:
        raise ToolValidationError(routing["reason"])
    adapter.validate_input(source)
    actual_hash = sha256_file(source)
    if actual_hash != evidence.sha256_hash:
        raise ToolValidationError("Original evidence hash mismatch; analysis was not started.")
    if not availability.detected:
        raise ToolValidationError(f"{DISPLAY_NAMES[tool_id]} is not available on this host.")
    reference = next_reference()
    run = ForensicToolRun(
        run_reference=reference, case_id=evidence.case_id, evidence_id=evidence.id,
        tool_id=tool_id, tool_name=DISPLAY_NAMES[tool_id], tool_version=availability.version,
        invocation_type=availability.invocation_type, status="Prepared",
        operator_user_id=user.id, operator_snapshot=user.username, selected_operation=operation,
        input_sha256=actual_hash, input_integrity_status="Verified", workspace_reference=reference.lower(),
        result_category="METADATA" if tool_id == "exiftool" else "FORENSIC_TOOL_RESULT",
    )
    db.session.add(run)
    db.session.flush()
    _custody(run, "Input integrity verified", user.username, f"Matched preserved hash for {evidence.evidence_number}.")
    return run


def _write_artifact(run, data: bytes, filename: str, artifact_type: str, parser: str) -> ForensicToolArtifact:
    if len(data) > MAX_RESULT_BYTES:
        raise ToolValidationError("Tool output exceeds the configured import limit.")
    destination = run_workspace(run) / Path(filename).name
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_bytes(data)
    temporary.replace(destination)
    digest = sha256_file(destination)
    artifact = ForensicToolArtifact(
        artifact_reference=f"{run.run_reference}-A{len(run.artifacts)+1:02d}", run=run,
        case_id=run.case_id, evidence_id=run.evidence_id, artifact_type=artifact_type,
        storage_filename=destination.name, media_type=mimetypes.guess_type(destination.name)[0] or "application/octet-stream",
        file_size=destination.stat().st_size, sha256_hash=digest, parser_name=parser, is_derived=True,
    )
    db.session.add(artifact)
    db.session.flush()
    return artifact


def execute_cli(evidence, tool_id, user, options=None) -> ForensicToolRun:
    run = create_run(evidence, tool_id, user, (options or {}).get("plugin"))
    adapter = registry().get(tool_id)
    source = evidence_path(evidence)
    run.status = "Running"
    _custody(run, "External tool execution started", user.username, f"{run.tool_name} {run.tool_version or 'version unavailable'}; adapter-owned arguments.")
    db.session.commit()
    try:
        result = adapter.execute(source, run_workspace(run), options)
        post_hash = sha256_file(source)
        if post_hash != run.input_sha256:
            raise ToolExecutionError("Original evidence changed during analysis.")
        artifact_type = "Raw Metadata" if tool_id == "exiftool" else "Normalized Tool Result"
        artifact = _write_artifact(run, result.stdout, f"{tool_id}-result.json", artifact_type, f"{tool_id}-parser-v1")
        run.post_run_sha256 = post_hash
        run.input_integrity_status = "Verified"
        run.summary = result.summary[:2000]
        run.structured_result_json = json.dumps(result.records[:200], ensure_ascii=False)[:100000]
        run.result_count = len(result.records)
        run.actual_execution = True
        run.status = "Completed With Warnings" if result.warning else "Completed"
        run.completed_at = utc_now()
        _custody(run, "Derived result captured", user.username, f"{artifact.artifact_reference}; SHA-256 {artifact.sha256_hash}.")
        _custody(run, "Post-analysis integrity verified", user.username, "Original evidence hash remained unchanged.")
        record_event("External forensic tool completed", "Forensic Tool", "Success", case_id=run.case_id,
                     target_type="ForensicToolRun", target_id=run.id, target_reference=run.run_reference,
                     details={"tool": run.tool_id, "version": run.tool_version, "artifact": artifact.artifact_reference,
                              "actual_execution": True}, commit=False)
        db.session.commit()
        return run
    except (ToolExecutionError, ToolValidationError, OSError, ValueError, json.JSONDecodeError) as exc:
        db.session.rollback()
        run = db.session.get(ForensicToolRun, run.id)
        run.status = "Failed"
        run.error_summary = str(exc)[:1500]
        run.completed_at = utc_now()
        run.post_run_sha256 = sha256_file(source) if source.is_file() else None
        _custody(run, "External tool execution failed", user.username, run.error_summary)
        record_event("External forensic tool failed", "Forensic Tool", "Failed", case_id=run.case_id,
                     target_type="ForensicToolRun", target_id=run.id, target_reference=run.run_reference,
                     details={"tool": run.tool_id, "error_type": type(exc).__name__}, commit=False)
        db.session.commit()
        return run


def prepare_autopsy(evidence, user) -> ForensicToolRun:
    run = create_run(evidence, "autopsy", user)
    source = evidence_path(evidence)
    handoff = {
        "schema": "medforensics-autopsy-handoff/1.0", "run_reference": run.run_reference,
        "case_reference": evidence.case.case_number, "evidence_reference": evidence.evidence_number,
        "evidence_path": str(source), "sha256": run.input_sha256, "operator": user.username,
        "instructions": ["Create/open the matching Autopsy case", "Add the evidence path as a data source", "Run ingest modules", "Export a CSV/JSON/TXT/HTML/XML result", "Return the export to this run"],
    }
    artifact = _write_artifact(run, json.dumps(handoff, indent=2).encode(), "autopsy-handoff.json", "Autopsy Handoff Manifest", "handoff-v1")
    run.status = "Awaiting External Analysis"
    run.summary = "Evidence integrity verified and a controlled Autopsy desktop handoff was prepared."
    _custody(run, "Autopsy handoff prepared", user.username, f"{artifact.artifact_reference}; original evidence remains read-only to MedForensics.")
    record_event("Autopsy handoff prepared", "Forensic Tool", "Success", case_id=run.case_id,
                 target_type="ForensicToolRun", target_id=run.id, target_reference=run.run_reference,
                 details={"tool": "autopsy", "version": run.tool_version}, commit=False)
    db.session.commit()
    return run


def launch_autopsy(run, user):
    if run.tool_id != "autopsy" or run.status not in {"Awaiting External Analysis", "Awaiting Import"}:
        raise ToolValidationError("This run is not ready for an Autopsy desktop handoff.")
    executable = registry().get("autopsy").configured_path()
    if not executable.is_file():
        raise ToolValidationError("Autopsy is unavailable.")
    subprocess.Popen([str(executable)], close_fds=True, shell=False)
    run.status = "Awaiting Import"
    _custody(run, "Autopsy desktop launched", user.username, "Investigator interaction is required; no analysis result is claimed yet.")
    record_event("Autopsy desktop launched", "Forensic Tool", "Success", case_id=run.case_id,
                 target_type="ForensicToolRun", target_id=run.id, target_reference=run.run_reference,
                 details={"tool": "autopsy", "human_in_the_loop": True}, commit=False)
    db.session.commit()


def launch_wireshark(evidence, user) -> ForensicToolRun:
    """Open a preserved packet capture in the installed read-only desktop companion."""
    run = create_run(evidence, "wireshark", user, "Desktop packet inspection")
    source = evidence_path(evidence)
    executable = registry().get("wireshark").configured_path()
    if not executable.is_file():
        raise ToolValidationError("Wireshark is unavailable.")
    try:
        subprocess.Popen([str(executable), "-r", str(source)], close_fds=True, shell=False)
        post_hash = sha256_file(source)
        if post_hash != run.input_sha256:
            raise ToolExecutionError("Original evidence changed while opening Wireshark.")
        run.status = "Completed With Warnings"
        run.actual_execution = True
        run.completed_at = utc_now()
        run.post_run_sha256 = post_hash
        run.summary = (
            "Wireshark desktop companion opened the verified capture read-only. "
            "No desktop result was captured; use the TShark adapter for persisted analysis."
        )
        _custody(run, "Wireshark desktop companion launched", user.username,
                 "The verified packet capture was opened with -r; no packet injection or modification was requested.")
        _custody(run, "Post-launch integrity verified", user.username,
                 "Original packet-capture hash remained unchanged.")
        record_event("Wireshark desktop companion launched", "Forensic Tool", "Success",
                     case_id=run.case_id, target_type="ForensicToolRun", target_id=run.id,
                     target_reference=run.run_reference,
                     details={"tool": "wireshark", "version": run.tool_version,
                              "desktop_companion": True, "captured_result": False}, commit=False)
        db.session.commit()
        return run
    except (OSError, ToolExecutionError) as exc:
        db.session.rollback()
        run = db.session.get(ForensicToolRun, run.id)
        run.status = "Failed"
        run.error_summary = f"Wireshark could not be opened safely: {type(exc).__name__}."
        run.completed_at = utc_now()
        _custody(run, "Wireshark desktop launch failed", user.username, run.error_summary)
        db.session.commit()
        return run


def import_autopsy_result(run, upload: FileStorage, user, *, analysis_attested: bool = False) -> ForensicToolRun:
    if run.tool_id != "autopsy" or run.status not in {"Awaiting External Analysis", "Awaiting Import"}:
        raise ToolValidationError("This run is not awaiting an Autopsy export.")
    if not analysis_attested:
        raise ToolValidationError("Investigator confirmation of the real Autopsy analysis is required.")
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in AUTOPSY_IMPORT_EXTENSIONS:
        raise ToolValidationError("Import an Autopsy CSV, JSON, TXT, HTML, or XML export.")
    destination = run_workspace(run) / f"autopsy-{Path(upload.filename or 'export').name}"
    upload.save(destination)
    if destination.stat().st_size > MAX_RESULT_BYTES:
        destination.unlink(missing_ok=True)
        raise ToolValidationError("The Autopsy export exceeds the import limit.")
    try:
        result = registry().get("autopsy").parse_export(
            destination, expected_case_reference=run.case.case_number
        )
        post_hash = sha256_file(evidence_path(run.evidence))
        if post_hash != run.input_sha256:
            raise ToolValidationError("Original evidence hash mismatch; the export was not accepted.")
        artifact = ForensicToolArtifact(
            artifact_reference=f"{run.run_reference}-A{len(run.artifacts)+1:02d}", run=run,
            case_id=run.case_id, evidence_id=run.evidence_id, artifact_type="Autopsy Export",
            storage_filename=destination.name, media_type=mimetypes.guess_type(destination.name)[0] or "application/octet-stream",
            file_size=destination.stat().st_size, sha256_hash=sha256_file(destination), parser_name="autopsy-import-v1", is_derived=True,
        )
        db.session.add(artifact)
        run.status = "Completed"
        run.actual_execution = True
        run.completed_at = utc_now()
        run.post_run_sha256 = post_hash
        run.summary = f"SOURCE TOOL: AUTOPSY {run.tool_version or 'version unavailable'} — {result.summary}"[:2000]
        run.structured_result_json = json.dumps(result.records[:200], ensure_ascii=False)[:100000]
        run.result_count = len(result.records)
        _custody(run, "Investigator-attested Autopsy export imported", user.username, f"{artifact.artifact_reference}; SHA-256 {artifact.sha256_hash}.")
        _custody(run, "Autopsy round-trip integrity verified", user.username, "Original evidence hash remained unchanged.")
        _custody(run, "Autopsy analysis run completed", user.username, "The human-in-the-loop desktop analysis and result round trip completed.")
        _custody(run, "Autopsy report provenance associated", user.username, f"SOURCE TOOL: AUTOPSY {run.tool_version}; linked to {run.case.case_number} and {run.evidence.evidence_number}.")
        record_event("Autopsy result imported", "Forensic Tool", "Success", case_id=run.case_id,
                     target_type="ForensicToolRun", target_id=run.id, target_reference=run.run_reference,
                     details={"tool": "autopsy", "artifact": artifact.artifact_reference,
                              "actual_execution": True, "investigator_attested": True}, commit=False)
        db.session.commit()
        return run
    except Exception:
        destination.unlink(missing_ok=True)
        db.session.rollback()
        raise
