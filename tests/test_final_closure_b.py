"""Final closure B: secure synthetic stream through human-confirmed case."""

from datetime import datetime, timedelta, timezone
import json

from app.extensions import db
from app.models import Case, Evidence, MFAIAnalysisRun, NormalizedEvent, User
from app.monitoring.models import CollectorState, IncidentCandidate, MonitoringEvent
from app.monitoring.services import cleanup_expired, collect_once, create_case_from_incident, process_once


def feed():
    start = datetime(2026, 9, 23, 8, 0, tzinfo=timezone.utc)
    events = []
    for index, (category, action, source) in enumerate((
        ("Authentication", "AUTH_FAILURE", "SYS-AUTH-001"),
        ("Network", "UNUSUAL_INTERNAL_CONNECTION", "SYS-FW-001"),
        ("EHR Access", "EHR_BULK_READ", "SYS-EHR-001"),
    ), 1):
        events.append({"cursor": index, "event_id": f"MER-TEST-{index}", "timestamp": (start + timedelta(seconds=index * 5)).isoformat(), "source_type": "System", "source_system": source, "username": "USER-DOC-001", "hostname": f"host-{index}", "event_category": category, "event_action": action, "severity": "High", "description": f"Synthetic {action.lower()}", "synthetic": True})
    return {"provider": "meridian", "synthetic": True, "events": events, "next_cursor": 3, "has_more": False}


class FakeProvider:
    def fetch(self, cursor, limit):
        return {**feed(), "events": feed()["events"][:limit]}


class NormalControlProvider:
    def fetch(self, cursor, limit):
        start = datetime(2026, 9, 23, 9, 0, tzinfo=timezone.utc)
        rows = [{"cursor": index, "event_id": f"NORMAL-{index}",
                 "timestamp": (start + timedelta(seconds=index * 10)).isoformat(),
                 "source_type": "Workstation", "source_system": "SYS-EHR-001",
                 "username": "USER-NURSE-001", "hostname": "WS-NURSE-001",
                 "event_category": "EHR Access", "event_action": "RECORD_VIEW",
                 "severity": "Informational", "description": "Routine synthetic record view",
                 "synthetic": True} for index in range(1, 8)]
        return {"provider": "meridian", "synthetic": True, "events": rows[:limit],
                "next_cursor": min(len(rows), limit), "has_more": False}


def test_bounded_collection_normalization_correlation_and_case_preservation(app, monkeypatch):
    import app.monitoring.services as services
    from app.mfai.history import RELEASE
    monkeypatch.setattr(services, "provider", lambda: FakeProvider())
    app.config.update(MONITORING_BATCH_SIZE=25, MONITORING_QUEUE_MAX=100, MFAI_ENABLED=True,
                      MFAI_MODEL_VERSION="v3", MFAI_BUNDLE_PATH=str(RELEASE))
    result = collect_once()
    assert result == {"received": 3, "fetched": 3, "has_more": False, "cursor": 3, "backpressure": False}
    assert process_once()["processed"] == 3
    events = db.session.scalars(db.select(MonitoringEvent).order_by(MonitoringEvent.id)).all()
    assert all(row.processing_state == "Processed" and row.normalized_event_id for row in events)
    assert all(row.rule_state == "Completed" for row in events)
    assert all(row.mfai_state == "Completed" and row.mfai_run_id for row in events)
    incident = db.session.scalar(db.select(IncidentCandidate))
    assert incident and incident.status == "New" and incident.case_id is None
    basis = json.loads(incident.correlation_basis_json)
    assert basis["ai_alone_is_never_sufficient"] is True and basis["source_diversity"] == 3
    admin = db.session.scalar(db.select(User).where(User.username == "test-admin"))
    case = create_case_from_incident(incident, admin)
    assert case.origin == "Incident" and case.source_incident_id == incident.id
    assert len(case.evidence_items) == 1 and len(case.normalized_events) == 3
    assert case.evidence_items[0].sha256_hash and incident.preserved_evidence_id == case.evidence_items[0].id
    assert case.timeline_runs[0].status.startswith("Completed") and case.detection_runs[0].status.startswith("Completed")
    assert db.session.scalar(db.select(db.func.count(MFAIAnalysisRun.id)).where(MFAIAnalysisRun.case_id == case.id)) == 3


def test_monitoring_ui_is_visible_role_guarded_and_not_fake(client, app):
    for path, text in (("/monitoring/live", b"Live Monitoring"), ("/monitoring/incidents", b"Incident Inbox"), ("/", b"Start Investigation")):
        response = client.get(path); assert response.status_code == 200 and text in response.data
    html = client.get("/monitoring/live").get_data(as_text=True)
    assert "EHR Connector" in html and "NOT CONFIGURED" in html and "No telemetry has been received" in html
    assert app.test_client().get("/monitoring/live").status_code == 302


def test_normal_control_can_trigger_sensitive_rule_without_false_incident(app, monkeypatch):
    import app.monitoring.services as services
    monkeypatch.setattr(services, "provider", lambda: NormalControlProvider())
    app.config.update(MONITORING_BATCH_SIZE=25, MONITORING_QUEUE_MAX=100)
    assert collect_once()["received"] == 7
    result = process_once()
    assert result["processed"] == 7 and result["incidents"] == 0
    assert db.session.scalar(db.select(db.func.count(IncidentCandidate.id))) == 0


def test_backpressure_and_retention_preserve_incident_rows(app, monkeypatch):
    import app.monitoring.services as services
    app.config["MONITORING_QUEUE_MAX"] = 1
    now = datetime.now(timezone.utc)
    row = MonitoringEvent(provider_id="meridian", external_event_id="queued", event_timestamp=now, source_type="System", source_system="Meridian", category="System", action="STATUS", severity="Low", description="queued", raw_payload_json="{}", expires_at=now - timedelta(hours=1))
    db.session.add(row); db.session.commit()
    monkeypatch.setattr(services, "provider", lambda: FakeProvider())
    assert collect_once()["backpressure"] is True
    row.processing_state = "Processed"; row.frozen = True; db.session.commit()
    assert cleanup_expired() == 0 and db.session.get(MonitoringEvent, row.id) is not None
    row.frozen = False; db.session.commit()
    assert cleanup_expired() == 1


def test_embedded_monitoring_worker_is_explicit_and_disabled_by_default(app):
    from app.monitoring.runtime import start_embedded_worker
    assert app.config["MONITORING_EMBEDDED_WORKER"] is False
    assert start_embedded_worker(app) is None


def test_meridian_monitoring_api_requires_token_and_exposes_only_observables(tmp_path):
    from meridian_app import create_meridian_app
    from app.digital_twin.models import TelemetryRecord
    token = "meridian-test-token-with-32-characters"
    meridian = create_meridian_app({"TESTING": True, "SECRET_KEY": "meridian-test-secret", "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path/'meridian-monitor.db').as_posix()}", "UPLOAD_FOLDER": str(tmp_path/'storage'), "WTF_CSRF_ENABLED": False, "RATELIMIT_ENABLED": False, "MERIDIAN_MONITORING_TOKEN": token})
    with meridian.app_context():
        db.create_all()
        # Satisfy the single-origin constraint with a compact synthetic session.
        from app.digital_twin.models import DigitalTwinHospital, SimulationSession
        hospital = DigitalTwinHospital(twin_reference="DT-T", name="Synthetic", description="Test", status="Ready", simulation_seed=1, created_by="Test")
        db.session.add(hospital); db.session.flush()
        session = SimulationSession(session_reference="SIM-T", hospital_id=hospital.id, scenario_code="SCN-NORMAL-001", random_seed=1, created_by="Test")
        db.session.add(session); db.session.flush()
        db.session.add(TelemetryRecord(session_id=session.id, sequence_number=1, event_identifier="API-E1", source_type="System", source_reference="SYS-EHR-001", simulated_timestamp=datetime.now(timezone.utc), event_category="EHR Access", event_action="RECORD_VIEW", severity="High", username="USER-SYN", message="Synthetic observable", payload_json=json.dumps({"ground_truth": "must-not-leak"})))
        db.session.commit()
        browser = meridian.test_client()
        assert browser.get("/monitoring/v1/events").status_code == 401
        response = browser.get("/monitoring/v1/events?after=0&limit=10", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        payload = response.get_json(); assert payload["synthetic"] is True and payload["events"][0]["event_id"] == "API-E1"
        assert "ground_truth" not in json.dumps(payload)


def test_meridian_demo_supports_normal_control_and_incident_modes(tmp_path):
    from meridian_app import create_meridian_app
    token = "meridian-test-token-with-32-characters"
    meridian = create_meridian_app({
        "TESTING": True, "SECRET_KEY": "meridian-test-secret",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path/'meridian-demo.db').as_posix()}",
        "UPLOAD_FOLDER": str(tmp_path/'storage'), "WTF_CSRF_ENABLED": False,
        "RATELIMIT_ENABLED": False, "MERIDIAN_MONITORING_TOKEN": token,
        "FINAL_DEMO_ENABLED": True,
    })
    with meridian.app_context():
        db.create_all()
        browser = meridian.test_client()
        headers = {"Authorization": f"Bearer {token}"}
        normal = browser.post("/monitoring/v1/demo?mode=normal", headers=headers)
        incident = browser.post("/monitoring/v1/demo?mode=incident", headers=headers)
        invalid = browser.post("/monitoring/v1/demo?mode=unknown", headers=headers)
        assert normal.status_code == 201 and normal.get_json()["mode"] == "normal"
        assert incident.status_code == 201 and incident.get_json()["mode"] == "incident"
        assert invalid.status_code == 400
        events = browser.get("/monitoring/v1/events?after=0&limit=100", headers=headers).get_json()["events"]
        identifiers = [row["event_id"] for row in events]
        assert events and all(row["synthetic"] is True for row in events)
        assert len(identifiers) == len(set(identifiers))
        assert all(value.startswith("SIM-") and ":SIM-S" in value for value in identifiers)
