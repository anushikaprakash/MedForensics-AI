"""Cloud-side queue and result validation for bounded forensic jobs."""

import json
import secrets
from datetime import timedelta
from pathlib import Path

from flask import current_app
from sqlalchemy import and_, or_

from app.evidence.services import evidence_path, sha256_file
from app.extensions import db
from app.forensic_tools.adapters.base import ToolValidationError
from app.forensic_tools.constants import DISPLAY_NAMES
from app.forensic_tools.compatibility import compatibility
from app.forensic_tools.registry import registry
from app.forensic_tools.adapters.volatility import ALLOWED_PLUGINS
from app.forensic_tools.services import _custody, _write_artifact, next_reference
from app.models import ForensicToolRun, ForensicWorker, ForensicWorkerJob, utc_now
from app.security.audit import record_event


WORKER_TOOLS = frozenset({"autopsy", "volatility3", "tshark", "yara", "exiftool"})


def _allowed(worker: ForensicWorker) -> set[str]:
    try:
        configured = set(json.loads(worker.allowed_tools_json))
    except (TypeError, json.JSONDecodeError):
        return set()
    return configured & WORKER_TOOLS


def queue_job(evidence, tool_id, user, options=None) -> ForensicToolRun:
    if tool_id not in WORKER_TOOLS:
        raise ToolValidationError("This tool cannot be executed by a remote forensic worker.")
    route = compatibility(evidence, tool_id)
    if not route["compatible"]:
        raise ToolValidationError(route["reason"])
    adapter = registry().get(tool_id)
    source = evidence_path(evidence)
    adapter.validate_input(source)
    actual_hash = sha256_file(source)
    if actual_hash != evidence.sha256_hash:
        raise ToolValidationError("Original evidence hash mismatch; analysis was not queued.")
    operation = options or {}
    if tool_id == "volatility3":
        plugin = operation.get("plugin")
        if plugin not in ALLOWED_PLUGINS:
            raise ToolValidationError("Unsupported Volatility operation.")
    elif operation:
        raise ToolValidationError("This tool does not accept browser-supplied arguments.")
    reference = next_reference()
    run = ForensicToolRun(
        run_reference=reference, case_id=evidence.case_id, evidence_id=evidence.id,
        tool_id=tool_id, tool_name=DISPLAY_NAMES[tool_id], tool_version=None,
        invocation_type="Authenticated forensic worker", status="Prepared",
        operator_user_id=user.id, operator_snapshot=user.username,
        selected_operation=operation.get("plugin"), input_sha256=actual_hash,
        input_integrity_status="Verified", workspace_reference=reference.lower(),
        summary="Queued for an authenticated, allowlisted forensic workstation.",
    )
    db.session.add(run)
    db.session.flush()
    job = ForensicWorkerJob(
        job_reference=f"FWJ-{secrets.token_hex(8)}", run=run, tool_id=tool_id,
        operation_json=json.dumps(operation, separators=(",", ":")), status="Queued",
        source_sha256=actual_hash,
    )
    db.session.add(job)
    _custody(run, "Worker job queued", user.username, "No arbitrary command or path was supplied.")
    record_event(
        "Forensic worker job queued", "Forensic Tool", "Success", case_id=run.case_id,
        target_type="ForensicToolRun", target_id=run.id, target_reference=run.run_reference,
        details={"tool": tool_id, "worker_job": job.job_reference}, commit=False,
    )
    db.session.commit()
    return run


def claim_job(worker: ForensicWorker) -> ForensicWorkerJob | None:
    now = utc_now()
    tools = sorted(_allowed(worker))
    if not tools:
        return None
    candidates = db.session.scalars(
        db.select(ForensicWorkerJob).where(
            ForensicWorkerJob.tool_id.in_(tools),
            or_(
                ForensicWorkerJob.status == "Queued",
                and_(ForensicWorkerJob.status == "Leased", ForensicWorkerJob.lease_expires_at < now),
            ),
        ).order_by(ForensicWorkerJob.created_at, ForensicWorkerJob.id).with_for_update(skip_locked=True).limit(1)
    ).all()
    if not candidates:
        db.session.commit()
        return None
    job = candidates[0]
    job.status = "Leased"
    job.worker = worker
    job.claimed_at = now
    lease_seconds = (
        current_app.config["WORKER_AUTOPSY_LEASE_SECONDS"]
        if job.tool_id == "autopsy" else current_app.config["WORKER_JOB_LEASE_SECONDS"]
    )
    job.lease_expires_at = now + timedelta(seconds=lease_seconds)
    job.run.status = "Awaiting External Analysis" if job.tool_id == "autopsy" else "Running"
    _custody(job.run, "Worker job leased", worker.worker_reference, f"Lease {job.job_reference} issued.")
    db.session.commit()
    return job


def accept_result(job: ForensicWorkerJob, worker: ForensicWorker, payload: dict, artifact_bytes: bytes) -> None:
    if job.status != "Leased" or job.worker_id != worker.id:
        raise ToolValidationError("This worker does not hold the active job lease.")
    now = utc_now()
    lease = job.lease_expires_at
    if lease is None or (lease.replace(tzinfo=now.tzinfo) if lease.tzinfo is None else lease) < now:
        raise ToolValidationError("The worker job lease expired.")
    source = evidence_path(job.run.evidence)
    source_hash = sha256_file(source)
    if source_hash != job.source_sha256 or payload.get("source_sha256") != job.source_sha256:
        raise ToolValidationError("Source evidence hash verification failed.")
    if payload.get("post_source_sha256") != job.source_sha256:
        raise ToolValidationError("Worker did not attest the unchanged post-run source hash.")
    if len(artifact_bytes) > current_app.config["WORKER_MAX_RESULT_BYTES"]:
        raise ToolValidationError("Worker result exceeds the configured limit.")
    if job.tool_id == "autopsy" and payload.get("human_operated") is not True:
        raise ToolValidationError("Autopsy results require human-operated analysis attestation.")
    try:
        records = payload.get("records", [])
        if not isinstance(records, list):
            raise TypeError
        encoded = json.dumps(records[:200], ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        raise ToolValidationError("Worker records are invalid.") from exc
    filename = "autopsy-worker-export.bin" if job.tool_id == "autopsy" else f"{job.tool_id}-worker-result.json"
    artifact = _write_artifact(
        job.run, artifact_bytes, filename,
        "Autopsy Export" if job.tool_id == "autopsy" else "Normalized Worker Result",
        f"{job.tool_id}-worker-v1",
    )
    run = job.run
    run.tool_version = str(payload.get("tool_version") or "unreported")[:40]
    run.post_run_sha256 = source_hash
    run.input_integrity_status = "Verified"
    run.summary = str(payload.get("summary") or "Worker result accepted.")[:2000]
    run.structured_result_json = encoded[:100000]
    run.result_count = len(records)
    run.actual_execution = True
    run.status = "Completed With Warnings" if payload.get("warning") else "Completed"
    run.completed_at = now
    job.status = "Completed"
    job.completed_at = now
    _custody(run, "Hashed worker result accepted", worker.worker_reference, f"{artifact.artifact_reference}; SHA-256 {artifact.sha256_hash}.")
    _custody(run, "Worker round-trip integrity verified", worker.worker_reference, "Original evidence hash remained unchanged.")
    record_event(
        "Forensic worker result accepted", "Forensic Tool", "Success", case_id=run.case_id,
        target_type="ForensicToolRun", target_id=run.id, target_reference=run.run_reference,
        details={"tool": run.tool_id, "worker": worker.worker_reference, "artifact": artifact.artifact_reference},
        commit=False,
    )
    db.session.commit()


def fail_job(job: ForensicWorkerJob, worker: ForensicWorker, message: str) -> None:
    if job.status != "Leased" or job.worker_id != worker.id:
        raise ToolValidationError("This worker does not hold the active job lease.")
    safe = " ".join((message or "Worker execution failed.").split())[:500]
    job.status = "Failed"
    job.error_summary = safe
    job.completed_at = utc_now()
    job.run.status = "Failed"
    job.run.error_summary = safe
    job.run.completed_at = utc_now()
    _custody(job.run, "Worker execution failed", worker.worker_reference, safe)
    db.session.commit()
