"""Phase 10 server-rendered UI and backend workflow integration."""

from app.digital_twin.evidence_generation import load_artifact_manifest
from app.digital_twin.models import DigitalTwinHospital, SimulationSession
from app.digital_twin.scenario_library import scenario_manifest
from app.extensions import db
from meridian_app import create_meridian_app


def _meridian_client(app):
    meridian = create_meridian_app({"TESTING": True, "SECRET_KEY": app.config["SECRET_KEY"],
        "SQLALCHEMY_DATABASE_URI": app.config["SQLALCHEMY_DATABASE_URI"],
        "UPLOAD_FOLDER": app.config["UPLOAD_FOLDER"], "WTF_CSRF_ENABLED": False})
    client = meridian.test_client()
    client.post('/login', data={'username':'test-admin','password':'Harbor Quartz 47! Beacon'})
    return client


def _setup(client):
    assert client.post("/digital-twin/setup").status_code == 302
    return db.session.scalar(db.select(DigitalTwinHospital))


def test_dashboard_uses_domain_and_registry_data(client, app):
    client = _meridian_client(app)
    hospital = _setup(client)
    page = client.get("/digital-twin")
    assert page.status_code == 200
    assert b"Synthetic environment" in page.data and b"AI MODE" not in page.data
    for asset in hospital.systems:
        assert asset.name.encode() in page.data
    for asset in hospital.devices:
        assert asset.device_name.encode() in page.data
    for scenario in scenario_manifest():
        assert scenario["name"].encode() in page.data
    assert b"Zombie Outbreak" not in page.data
    assert b"Quick Demonstration" in page.data
    assert b"Generate Normal Activity" in page.data
    assert b"Generate Authentication Attack" in page.data
    assert b'value="SCN-NORMAL-001"' in page.data
    assert b'value="SCN-CREDENTIAL-001"' in page.data


def test_ui_route_end_to_end_run_evidence_and_case(client, app):
    client = _meridian_client(app)
    hospital = _setup(client)
    response = client.post(f"/digital-twin/{hospital.id}/control", data={
        "action": "start", "scenario_code": "SCN-NORMAL-001",
        "random_seed": "42", "simulation_start": "2026-08-01T08:00",
        "duration_minutes": "30", "event_volume": "LOW", "intensity": "MEDIUM",
    })
    assert response.status_code == 302
    run = db.session.scalar(db.select(SimulationSession))
    assert run.status == "Completed" and run.generated_event_count > 0
    result_page = client.get(response.location)
    assert run.session_reference.encode() in result_page.data
    assert str(run.generated_event_count).encode() in result_page.data

    assert client.post(f"/digital-twin/sessions/{run.id}/generate-evidence").status_code == 302
    manifest = load_artifact_manifest(run.session_reference)
    evidence_page = client.get(response.location)
    assert manifest["artifacts"][0]["content_sha256"].encode() in evidence_page.data
    assert b"VERIFIED" in evidence_page.data
    assert b"Send / Import to MedForensics" in evidence_page.data
    assert b"127.0.0.1:5077/evidence/import-meridian" in evidence_page.data

    package = client.get(f"/digital-twin/sessions/{run.id}/evidence-package.zip")
    assert package.status_code == 200 and package.mimetype == "application/zip"
    assert client.post(f"/digital-twin/sessions/{run.id}/import/new", data={}).status_code == 404
    linked_page = client.get(response.location)
    assert b"Open Investigation" not in linked_page.data


def test_invalid_ui_configuration_is_rejected_without_run(client, app):
    client = _meridian_client(app)
    hospital = _setup(client)
    response = client.post(f"/digital-twin/{hospital.id}/control", data={
        "action": "start", "scenario_code": "SCN-NORMAL-001", "random_seed": "-1",
        "simulation_start": "2026-08-01T08:00", "duration_minutes": "1",
        "event_volume": "LOW", "intensity": "MEDIUM", "system_ids": "SYS-NOT-REAL",
    }, follow_redirects=True)
    assert response.status_code == 200 and db.session.scalar(db.select(db.func.count(SimulationSession.id))) == 0
    assert b"Seed" in response.data or b"duration" in response.data
