"""Comprehensive UI checks with copied database AND redirected private storage.

All writes stay in tmp/frontend-repair. No production route/service is replaced.
Only the existing application's interfaces are exercised by the browser child.
"""
import ast
import hashlib
import inspect
import json
import logging
import os
from pathlib import Path
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")
from app import create_app
from app.config import configuration_for_environment
from app.extensions import db
from app.models import User
from app.monitoring.providers import MeridianCollector, CollectorError
from werkzeug.serving import make_server
from flask import url_for


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main():
    stage = "before" if "--before" in sys.argv else "probe" if "--probe" in sys.argv else "icons" if "--icon-only" in sys.argv else "retry" if "--actions-only" in sys.argv else "linkcheck" if "--links-only" in sys.argv else "references" if "--references-only" in sys.argv else "extended" if "--extended-only" in sys.argv else "extras" if "--extras-only" in sys.argv else "after"
    if "--remaining-only" in sys.argv:
        stage = "remaining"
    if "--final" in sys.argv:
        stage = "final-links" if "--links-only" in sys.argv else "final"
    output = ROOT / "outputs/icon-system-20261019" if "--icon-only" in sys.argv else ROOT / "outputs/frontend-repair-20261019" / stage
    output.mkdir(parents=True, exist_ok=True)
    scratch = ROOT / "tmp/frontend-repair" / stage / ("run-" + secrets.token_hex(6))
    scratch.mkdir(parents=True, exist_ok=True)
    database = scratch / "app.db"
    production_db = ROOT / "instance/medforensics.db"
    production_database_hash = digest(production_db)
    # Discovered audit-row IDs belong to the exact earlier QA snapshot. Keep
    # those records present when checking every individual recorded link.
    prior_snapshot = "--links-only" in sys.argv
    prior_stage = "final" if "--final" in sys.argv else "after"
    prior_paths_file = ROOT / "outputs/frontend-repair-20261019" / prior_stage / "runtime-paths.json"
    prior_scratch = Path(json.loads(prior_paths_file.read_text(encoding="utf-8"))["scratch"]) if prior_snapshot and prior_paths_file.is_file() else ROOT / "tmp/frontend-repair" / prior_stage
    source_db = prior_scratch / "app.db" if prior_snapshot else production_db
    (output / "runtime-paths.json").write_text(json.dumps({"scratch": str(scratch), "database": str(database)}, indent=2), encoding="utf-8")
    source_database_hash = digest(source_db)
    with sqlite3.connect(f"file:{source_db}?mode=ro", uri=True) as source:
        with sqlite3.connect(database) as destination:
            source.backup(destination)
    with sqlite3.connect(database) as snapshot:
        assert snapshot.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    manifest = {"source_kind": "previous isolated audit snapshot" if prior_snapshot else "operational database read-only snapshot", "source_sha256": source_database_hash, "snapshot_sha256": digest(database), "sqlite_integrity": "ok", "artifacts": []}
    original = configuration_for_environment()
    keys = ("UPLOAD_FOLDER", "REPORT_FOLDER", "GENERATED_REPORTS_FOLDER", "BACKUP_FOLDER", "PACKAGE_FOLDER", "FORENSIC_WORKSPACE_ROOT", "FORENSIC_ACQUISITION_ROOT", "RESEARCH_DATA_FOLDER")
    config = {"TESTING": False, "DEBUG": False, "STORAGE_ROOT": str(scratch),
              "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database.as_posix()}",
              "SECRET_KEY": secrets.token_urlsafe(40), "SESSION_COOKIE_SECURE": False,
              "WTF_CSRF_ENABLED": True, "MONITORING_EMBEDDED_WORKER_ENABLED": False,
              "RATELIMIT_ENABLED": False}
    protected = {}
    for key in keys:
        destination = scratch / key.lower()
        config[key] = str(destination)
        source = prior_scratch / key.lower() if prior_snapshot else Path(getattr(original, key))
        # Copy source artifacts so verification/regeneration never reaches originals.
        if source.is_dir() and key != "BACKUP_FOLDER":
            for p in source.rglob("*"):
                if p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(source.resolve()):
                    protected[str(p)] = digest(p)
            shutil.copytree(source, destination, dirs_exist_ok=True,
                            ignore=lambda folder, names: [n for n in names if (Path(folder) / n).is_symlink()])
            for p in source.rglob("*"):
                if p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(source.resolve()):
                    copied = destination / p.relative_to(source)
                    original_hash = digest(p)
                    assert digest(copied) == original_hash
                    manifest["artifacts"].append({"directory": key, "relative_path": p.relative_to(source).as_posix(), "sha256": original_hash})
        destination.mkdir(parents=True, exist_ok=True)
    config["GENERATED_REPORTS_FOLDER"] = config["REPORT_FOLDER"]
    (output / "backup-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    application = create_app(config)
    password = secrets.token_urlsafe(30)
    with application.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "frontend-repair-verification"))
        if user is None:
            user = User(username="frontend-repair-verification", display_name="Frontend Verification", role="Administrator", is_active=True)
            db.session.add(user)
        user.set_password(password)
        user.must_change_password = False
        db.session.commit()
        routes = []
        for rule in sorted(application.url_map.iter_rules(), key=lambda r: (r.rule, r.endpoint)):
            view = inspect.unwrap(application.view_functions[rule.endpoint])
            try:
                source = inspect.getsource(view)
                parsed = ast.parse(source)
                templates = [n.args[0].value for n in ast.walk(parsed) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "render_template" and n.args and isinstance(n.args[0], ast.Constant)]
                file = str(Path(inspect.getsourcefile(view)).relative_to(ROOT)).replace("\\", "/")
            except (OSError, TypeError, ValueError, SyntaxError):
                source, templates, file = "", [], "framework"
            routes.append({"route": rule.rule, "endpoint": rule.endpoint,
                           "methods": sorted(rule.methods - {"OPTIONS", "HEAD"}),
                           "source": file, "templates": templates,
                           "kind": "HTML" if templates else "JSON/API" if "jsonify" in source else "download" if "send_file" in source else "action/redirect"})
        (output / "route-inventory.json").write_text(json.dumps(routes, indent=2), encoding="utf-8")
        from app import models
        from app.edge.models import EdgeDevice
        from app.research.models import Experiment, ExperimentRun
        from app.monitoring.models import IncidentCandidate
        model_names = {"case_id": "Case", "evidence_id": "Evidence", "event_id": "NormalizedEvent", "finding_id": "ForensicFinding", "claim_id": "Claim", "entry_id": "TimelineEntry", "user_id": "User", "audit_id": "SecurityAuditLog", "package_id": "InvestigationPackage", "import_id": "MeridianPackageImport", "acquisition_id": "ForensicAcquisition", "artifact_id": "ForensicToolArtifact", "investigation_id": "ConnectedInvestigation", "mfai_run_id": "MFAIAnalysisRun"}
        examples = []
        with application.test_request_context():
            for rule in application.url_map.iter_rules():
                if "GET" not in rule.methods or not rule.arguments or rule.endpoint == "static":
                    continue
                values = {}
                for argument in rule.arguments:
                    model = getattr(models, model_names.get(argument, ""), None)
                    if argument == "device_id": model = EdgeDevice
                    if argument == "experiment_id": model = Experiment
                    if argument == "incident_id": model = IncidentCandidate
                    if argument == "run_id":
                        name = {"reports": "ReportGenerationRun", "timeline": "TimelineRun", "claims": "VerificationRun", "ai_assistant": "AIAnalysisRun", "forensic_tools": "ForensicToolRun", "detection": "DetectionRun", "events": "ParsingRun"}.get(rule.endpoint.split('.')[0])
                        model = getattr(models, name, None) if name else None
                        if rule.endpoint.startswith('research.'): model = ExperimentRun
                    if model is not None:
                        row = db.session.scalar(db.select(model).order_by(model.id.desc()).limit(1))
                        if row is not None: values[argument] = row.id
                if set(values) == rule.arguments:
                    examples.append({"url": url_for(rule.endpoint, **values), "endpoint": rule.endpoint})
        (output / "route-examples.json").write_text(json.dumps(examples, indent=2), encoding="utf-8")
        token = str(application.config.get("MERIDIAN_MONITORING_TOKEN") or "")
        url = application.config.get("MERIDIAN_BASE_URL") or "http://127.0.0.1:5088"
        parsed_url = urlsplit(url)
        health = {"base_url": url, "credential_configured": len(token) >= 24, "health_path": "/monitoring/v1/health"}
        try:
            with socket.create_connection((parsed_url.hostname, parsed_url.port or 80), timeout=3):
                health["tcp_connection"] = "accepted"
        except OSError as error:
            health["tcp_connection"] = "failed"
            health["socket_error_type"] = type(error).__name__
            health["socket_error_code"] = error.errno
        try:
            health["actual_health_response"] = MeridianCollector(url, token, 5).health()
        except CollectorError as error:
            health.update(collector_error_kind=error.kind, collector_error=str(error))
        (output / "meridian-diagnosis.json").write_text(json.dumps(health, indent=2), encoding="utf-8")
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    server = make_server("127.0.0.1", 0, application, threaded=True)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    environment = os.environ.copy()
    environment.update(MF_UI_BASE_URL=f"http://127.0.0.1:{server.server_port}", MF_UI_USERNAME="frontend-repair-verification", MF_UI_PASSWORD=password,
                       MF_REPAIR_OUTPUT=str(output), MF_REPAIR_SCRATCH=str(scratch))
    try:
        result = subprocess.run(["node", "tests/frontend/repair.spec.cjs", *sys.argv[1:]], cwd=ROOT, env=environment)
        return_code = result.returncode
    finally:
        server.shutdown()
        worker.join(timeout=5)
        artifact_changes = [str(Path(p).relative_to(ROOT)) for p, h in protected.items() if not Path(p).is_file() or digest(Path(p)) != h]
        safety = {"source_database_unchanged": digest(source_db) == source_database_hash,
                  "operational_database_unchanged": digest(production_db) == production_database_hash,
                  "source_kind": manifest["source_kind"],
                  "source_artifact_files_checked": len(protected), "changed_source_artifacts": artifact_changes,
                  "storage_redirected": True, "csrf_enabled": True}
        (output / "runtime-preservation.json").write_text(json.dumps(safety, indent=2), encoding="utf-8")
        assert safety["source_database_unchanged"] and not artifact_changes, safety
    return return_code


if __name__ == "__main__":
    raise SystemExit(main())
