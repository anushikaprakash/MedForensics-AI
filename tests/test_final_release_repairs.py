"""Regression coverage for the final compatibility and local-connector repairs."""

import json
from pathlib import Path

from app import create_app
from app.investigation import connected as connected_service
from app.local_connector_config import configure_local_connector
from app.monitoring.providers import CollectorError, MeridianCollector
from meridian_app import create_meridian_app


def test_local_connector_bootstrap_is_shared_and_not_committed(tmp_path):
    config_path = tmp_path / "local_connector.json"
    med = {"ENVIRONMENT_NAME": "development", "TESTING": True,
           "LOCAL_CONNECTOR_BOOTSTRAP": True, "LOCAL_CONNECTOR_CONFIG_PATH": str(config_path)}
    meridian = dict(med)
    configure_local_connector(med, tmp_path)
    configure_local_connector(meridian, tmp_path)
    assert med["MERIDIAN_MONITORING_TOKEN"] == meridian["MERIDIAN_MONITORING_TOKEN"]
    assert len(med["MERIDIAN_MONITORING_TOKEN"]) >= 24
    assert med["MERIDIAN_BASE_URL"] == "http://127.0.0.1:5088"
    assert config_path.exists()
    launcher = (Path(__file__).resolve().parents[1] / "scripts/windows/start_medforensics_demo.cmd").read_text()
    assert "mfai-local-demo-connector-2026-only" not in launcher


def test_explicit_connector_configuration_wins(tmp_path):
    config = {"ENVIRONMENT_NAME": "development", "TESTING": False,
              "MERIDIAN_BASE_URL": "http://127.0.0.1:5999",
              "MERIDIAN_MONITORING_TOKEN": "explicit-token-with-at-least-24-chars"}
    configure_local_connector(config, tmp_path)
    assert config["MERIDIAN_BASE_URL"] == "http://127.0.0.1:5999"
    assert config["MERIDIAN_MONITORING_TOKEN"].startswith("explicit-token")
    assert not (tmp_path / "instance/local_connector.json").exists()


def test_production_never_bootstraps_local_connector(tmp_path):
    config = {"ENVIRONMENT_NAME": "production", "TESTING": False}
    configure_local_connector(config, tmp_path)
    assert "MERIDIAN_MONITORING_TOKEN" not in config
    assert not (tmp_path / "instance/local_connector.json").exists()


def test_meridian_status_reports_real_health_and_authentication(client, app, monkeypatch):
    app.config["MERIDIAN_MONITORING_TOKEN"] = "test-token-with-at-least-24-characters"
    monkeypatch.setattr(MeridianCollector, "health", lambda self: {"status": "ok"})
    response = client.get("/investigations/meridian-status")
    assert response.status_code == 200
    assert response.json["status"] == "CONNECTED"
    assert response.json["service"] == "ONLINE"
    assert response.json["authentication"] == "VERIFIED"
    assert "token" not in json.dumps(response.json).lower()


def test_meridian_status_distinguishes_auth_failure(client, app, monkeypatch):
    app.config["MERIDIAN_MONITORING_TOKEN"] = "test-token-with-at-least-24-characters"
    def fail(_self):
        raise CollectorError("credential rejected", kind="AUTH_FAILED")
    monkeypatch.setattr(MeridianCollector, "health", fail)
    response = client.get("/investigations/meridian-status")
    assert response.status_code == 200
    assert response.json["status"] == "AUTH FAILED"
    assert response.json["service"] == "ONLINE"
    assert response.json["authentication"] == "FAILED"


def test_historical_tool_detail_normalizes_legacy_dict_payload(client, app):
    from app.extensions import db
    from app.models import Case, Evidence, ForensicToolRun
    with app.app_context():
        case = Case(case_number="MF-LEGACY-1", title="Historical run compatibility",
            hospital_name="Synthetic Hospital", incident_type="Other", status="Open", priority="Medium")
        db.session.add(case); db.session.flush()
        evidence = Evidence(case_id=case.id, evidence_number="EV-LEGACY-001",
            original_filename="legacy.json", stored_filename="legacy-fixture.json",
            file_extension=".json", mime_type="application/json", evidence_type="Hospital Server Log",
            source_system="Historical fixture", file_size=2, sha256_hash="a" * 64,
            uploaded_by="Regression test", integrity_status="Verified")
        db.session.add(evidence); db.session.flush()
        run = ForensicToolRun(case_id=case.id, evidence_id=evidence.id,
            run_reference="FTR-LEGACY-001", tool_id="tshark", tool_name="TShark",
            invocation_type="CLI", status="Completed", input_sha256="a" * 64,
            input_integrity_status="Verified", workspace_reference="legacy-workspace-001",
            structured_result_json=json.dumps({"legacy": True}), result_count=1,
            actual_execution=True, operator_snapshot="Historical operator")
        db.session.add(run); db.session.commit(); run_id = run.id
    response = client.get(f"/tool-runs/{run_id}")
    assert response.status_code == 200
    assert b"FTR-LEGACY-001" in response.data
    assert b"legacy" in response.data
    assert b"Back to Forensic Analysis" in response.data


def test_start_page_contains_live_connector_status_ui(client):
    response = client.get("/investigations/start")
    assert response.status_code == 200
    for expected in (b"Meridian connector status", b"Service", b"Authentication",
                     b"Base URL", b"Last health check", b"Retry connection check"):
        assert expected in response.data
