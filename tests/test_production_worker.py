"""Production health/config and constrained forensic-worker round trip."""

import hashlib
import io
import json

from werkzeug.datastructures import FileStorage

from app.evidence.services import store_evidence_file
from app.extensions import db
from app.forensic_worker.authentication import issue_token
from app.forensic_worker.services import queue_job
from app.models import Case, ForensicToolArtifact, ForensicToolRun, ForensicWorker, ForensicWorkerJob, User


def _queue(app):
    with app.app_context():
        app.config.update(
            WORKER_TOKEN_PEPPER="Synthetic-production-worker-pepper-97!North",
            WORKER_JOB_LEASE_SECONDS=300,
            WORKER_MAX_DOWNLOAD_BYTES=1024 * 1024,
            WORKER_MAX_RESULT_BYTES=1024 * 1024,
        )
        user = db.session.scalar(db.select(User).where(User.username == "test-admin"))
        case = Case(
            case_number="MF-2026-9001", title="Synthetic worker test", hospital_name="Synthetic Hospital",
            incident_type="Other", status="Open", priority="Medium", investigator_name=user.display_name,
        )
        db.session.add(case)
        db.session.flush()
        content = b"synthetic worker evidence\n"
        evidence = store_evidence_file(
            case.id, FileStorage(stream=io.BytesIO(content), filename="worker.txt", content_type="text/plain"),
            {"original_filename": "worker.txt", "file_extension": ".txt", "mime_type": "text/plain", "file_size": len(content)},
            {"evidence_type": "Other", "source_system": "Synthetic fixture", "description": "No PHI", "uploaded_by": user.username, "notes": None},
        )
        run = queue_job(evidence, "yara", user)
        worker = ForensicWorker(
            worker_reference="worker9001", display_name="Synthetic Test Worker",
            token_digest="pending", allowed_tools_json=json.dumps(["yara"]),
        )
        db.session.add(worker)
        token = issue_token(worker)
        db.session.commit()
        return run.id, worker.id, token, hashlib.sha256(content).hexdigest()


def test_worker_requires_bearer_and_exposes_no_generic_command(client):
    assert client.post("/worker/v1/claim").status_code == 401
    assert client.post("/worker/v1/execute").status_code == 404
    assert client.post("/worker/v1/powershell").status_code == 404


def test_worker_round_trip_is_hashed_leased_and_audited(app, unauthenticated_client):
    run_id, worker_id, token, source_hash = _queue(app)
    headers = {"Authorization": f"Bearer {token}"}
    claim = unauthenticated_client.post("/worker/v1/claim", headers=headers)
    assert claim.status_code == 200
    job = claim.get_json()["job"]
    assert job["tool_id"] == "yara" and job["source_sha256"] == source_hash
    assert set(job["operation"]) == set()
    evidence = unauthenticated_client.get(job["download_url"], headers=headers)
    assert evidence.status_code == 200
    assert hashlib.sha256(evidence.data).hexdigest() == source_hash
    metadata = {
        "source_sha256": source_hash, "post_source_sha256": source_hash,
        "tool_version": "4.5.5", "summary": "One synthetic rule match.",
        "records": [{"rule": "Synthetic_Marker"}], "warning": False, "human_operated": False,
    }
    result = unauthenticated_client.post(
        f"/worker/v1/jobs/{job['reference']}/result", headers=headers,
        data={"metadata": json.dumps(metadata), "artifact": (io.BytesIO(b'[{"rule":"Synthetic_Marker"}]'), "result.json")},
        content_type="multipart/form-data",
    )
    assert result.status_code == 200
    with app.app_context():
        run = db.session.get(ForensicToolRun, run_id)
        worker_job = db.session.scalar(db.select(ForensicWorkerJob).where(ForensicWorkerJob.run_id == run_id))
        artifact = db.session.scalar(db.select(ForensicToolArtifact).where(ForensicToolArtifact.run_id == run_id))
        assert run.status == "Completed" and run.actual_execution is True
        assert run.input_sha256 == run.post_run_sha256 == source_hash
        assert worker_job.status == "Completed" and worker_job.worker_id == worker_id
        assert artifact.sha256_hash == hashlib.sha256(b'[{"rule":"Synthetic_Marker"}]').hexdigest()
        assert any(event.action == "Worker round-trip integrity verified" for event in run.custody_events)


def test_revoked_worker_token_is_rejected(app, unauthenticated_client):
    _run_id, worker_id, token, _source_hash = _queue(app)
    with app.app_context():
        worker = db.session.get(ForensicWorker, worker_id)
        worker.is_active = False
        db.session.commit()
    assert unauthenticated_client.post(
        "/worker/v1/heartbeat", headers={"Authorization": f"Bearer {token}"}
    ).status_code == 401


def test_health_fails_closed_when_private_storage_is_missing(app, unauthenticated_client, tmp_path):
    app.extensions["private_storage"].directories["PACKAGE_FOLDER"] = tmp_path / "not-created"
    response = unauthenticated_client.get("/health")
    assert response.status_code == 503
    assert response.get_json() == {
        "status": "unavailable", "application": "MedForensics AI", "version": app.config["APP_VERSION"],
    }
