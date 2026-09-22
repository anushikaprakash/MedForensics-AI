"""Small JSON protocol for authorized workstation agents; never a shell API."""

import json

from flask import abort, current_app, jsonify, request, send_file, url_for

from app.evidence.services import evidence_path
from app.extensions import db, limiter
from app.forensic_tools.adapters.base import ToolValidationError
from app.models import ForensicWorkerJob

from . import forensic_worker
from .authentication import authenticate_worker
from .services import accept_result, claim_job, fail_job


def _worker():
    worker = authenticate_worker()
    if worker is None:
        abort(401)
    return worker


def _leased_job(reference, worker):
    job = db.session.scalar(db.select(ForensicWorkerJob).where(ForensicWorkerJob.job_reference == reference))
    if job is None or job.worker_id != worker.id:
        abort(404)
    return job


@forensic_worker.post("/heartbeat")
@limiter.limit("30 per minute")
def heartbeat():
    worker = _worker()
    db.session.commit()
    return jsonify({"ok": True, "worker_reference": worker.worker_reference})


@forensic_worker.post("/claim")
@limiter.limit("30 per minute")
def claim():
    worker = _worker()
    job = claim_job(worker)
    if job is None:
        return jsonify({"job": None})
    source = evidence_path(job.run.evidence)
    if source.stat().st_size > current_app.config["WORKER_MAX_DOWNLOAD_BYTES"]:
        fail_job(job, worker, "Evidence exceeds this deployment's worker download limit.")
        return jsonify({"job": None})
    return jsonify({"job": {
        "reference": job.job_reference,
        "run_reference": job.run.run_reference,
        "tool_id": job.tool_id,
        "operation": json.loads(job.operation_json),
        "evidence_filename": job.run.evidence.original_filename,
        "size_bytes": source.stat().st_size,
        "source_sha256": job.source_sha256,
        "download_url": url_for("forensic_worker.download", reference=job.job_reference, _external=True),
        "human_operated": job.tool_id == "autopsy",
    }})


@forensic_worker.get("/jobs/<reference>/evidence")
@limiter.limit("10 per minute")
def download(reference):
    worker = _worker()
    job = _leased_job(reference, worker)
    path = evidence_path(job.run.evidence)
    if not path.is_file() or path.stat().st_size > current_app.config["WORKER_MAX_DOWNLOAD_BYTES"]:
        abort(404)
    return send_file(path, as_attachment=True, download_name="evidence" + path.suffix)


@forensic_worker.post("/jobs/<reference>/result")
@limiter.limit("10 per minute")
def result(reference):
    worker = _worker()
    job = _leased_job(reference, worker)
    try:
        payload = request.form.get("metadata", "")
        metadata = json.loads(payload)
        upload = request.files.get("artifact")
        if upload is None:
            raise ToolValidationError("A derived result artifact is required.")
        data = upload.stream.read(current_app.config["WORKER_MAX_RESULT_BYTES"] + 1)
        accept_result(job, worker, metadata, data)
    except (json.JSONDecodeError, ToolValidationError) as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    return jsonify({"ok": True, "run_reference": job.run.run_reference})


@forensic_worker.post("/jobs/<reference>/failure")
@limiter.limit("10 per minute")
def failure(reference):
    worker = _worker()
    job = _leased_job(reference, worker)
    try:
        fail_job(job, worker, (request.get_json(silent=True) or {}).get("message", ""))
    except ToolValidationError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    return jsonify({"ok": True})
