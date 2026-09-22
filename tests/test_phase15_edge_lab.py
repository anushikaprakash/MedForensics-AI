"""Phase 15 optional edge gateway, virtual transport, and safety validation."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from app import create_app
from app.cases.services import create_case
from app.digital_twin.models import IngestionBatch, TelemetryRecord
from app.edge.exporters import session_csv, session_document
from app.edge.ingestion import ingest_telemetry
from app.edge.models import EdgeDevice, EdgeSession
from app.edge.protocol import decode_line, encode_line
from app.edge.provisioning import provision_device, revoke_device, rotate_token
from app.edge.status import connection_status
from app.edge.validators import EdgeValidationError, validate_telemetry
from app.extensions import db
from app.models import CaseAssignment, Evidence, NormalizedEvent, SecurityAuditLog, User
from tools.edge_agent.agent import EdgeAgent
from tools.edge_agent.config import AgentConfig
from tools.edge_agent.serial_transport import SerialTransport
from tools.edge_agent.virtual_transport import FakeSerialTransport
from tools.virtual_edge_device import SCENARIOS, generate_events


def _admin():
    return db.session.scalar(db.select(User).where(User.username == "test-admin"))


def _research_case(title="Edge Lab Test"):
    case = create_case(
        title=title,
        hospital_name="Synthetic Meridian Edge Lab",
        incident_type="Medical Device Security Event",
        description="[MEDFORENSICS_EDGE_LAB] Synthetic cybersecurity telemetry only.",
        status="Under Investigation",
        priority="Medium",
        investigator_name="Test Administrator",
        is_research_case=True,
    )
    db.session.commit()
    return case


def _device(hardware="Virtual Device"):
    case = _research_case()
    device, token = provision_device({
        "display_name": "Virtual Edge One" if hardware == "Virtual Device" else "Optional ESP32 One",
        "hardware_type": hardware,
        "transport": "Virtual" if hardware == "Virtual Device" else "USB Serial",
        "assigned_case_id": str(case.id),
        "firmware_label": "synthetic-demo-1.0",
    }, _admin())
    return device, token


def _event(sequence=1, event_type="heartbeat", **overrides):
    value = {
        "protocol": "MF-EDGE/1.0",
        "sequence": sequence,
        "device_uptime_ms": sequence * 1000,
        "event_type": event_type,
        "category": "Availability" if event_type == "heartbeat" else "System",
        "severity": "Informational",
        "message": "Synthetic edge event for forensic testing",
        "metadata": {"demo": True},
    }
    value.update(overrides)
    return value


def _post(client, token, event, **kwargs):
    headers = {"Authorization": f"Bearer {token}"}
    headers.update(kwargs.pop("headers", {}))
    return client.post("/edge/v1/telemetry", json=event, headers=headers, **kwargs)


def test_protocol_round_trip_and_ndjson_boundary():
    event = _event()
    assert decode_line(encode_line(event)) == event
    with pytest.raises(ValueError):
        decode_line("{}\n{}")
    with pytest.raises(ValueError):
        encode_line({"protocol": "unsafe"})


@pytest.mark.parametrize("scenario", sorted(SCENARIOS))
def test_every_virtual_scenario_uses_valid_safe_protocol(scenario):
    events = list(generate_events(scenario))
    assert len(events) == 10 and events[0]["sequence"] == 1 and events[-1]["sequence"] == 10
    assert all(validate_telemetry(item)["protocol"] == "MF-EDGE/1.0" for item in events)
    assert not any("patient" in json.dumps(item).lower() for item in events)


@pytest.mark.parametrize(
    "key", ("patient_name", "patient_id", "mrn", "diagnosis", "medication", "dosage",
             "prescription", "date_of_birth", "phone", "address", "clinical_note"),
)
def test_clinical_fields_are_rejected_without_exposing_values(key):
    event = _event(metadata={key: "SECRET CLINICAL VALUE"})
    with pytest.raises(EdgeValidationError) as raised:
        validate_telemetry(event)
    assert raised.value.code == "clinical_field_rejected"
    assert "SECRET CLINICAL VALUE" not in str(raised.value)


@pytest.mark.parametrize("event_type", ("medication_administered", "dose_changed", "ventilation_changed", "therapy_started", "therapy_stopped"))
def test_clinical_event_types_are_rejected(event_type):
    with pytest.raises(EdgeValidationError) as raised:
        validate_telemetry(_event(event_type=event_type))
    assert raised.value.code == "event_type"


def test_schema_rejects_unknown_fields_invalid_sequence_and_oversized_metadata():
    with pytest.raises(EdgeValidationError):
        validate_telemetry(_event(case_id=99))
    with pytest.raises(EdgeValidationError):
        validate_telemetry(_event(sequence=True))
    with pytest.raises(EdgeValidationError):
        validate_telemetry(_event(metadata={"value": "x" * 301}))


def test_provisioning_uses_non_reusable_references_hash_only_and_one_time_token(app):
    first, token = _device()
    first_hash = first.token_hash
    db.session.delete(first)
    db.session.commit()
    second, _ = _device()
    assert first.edge_reference != second.edge_reference
    assert token not in first_hash and len(first_hash) == 64
    assert second.edge_reference.startswith("EDGE-")


def test_optional_esp32_is_explicitly_pending_not_claimed_tested(app):
    device, _ = _device("ESP32 Synthetic IoMT Device")
    assert device.validation_status == "Physical Hardware Validation: PENDING"


def test_machine_endpoint_requires_bearer_json_localhost_and_size(client, app):
    device, token = _device()
    assert client.post("/edge/v1/telemetry", json=_event()).status_code == 401
    assert _post(client, "wrong.token", _event()).status_code == 401
    wrong_type = client.post(
        "/edge/v1/telemetry", data="{}",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "text/plain"},
    )
    assert wrong_type.status_code == 415
    external = _post(client, token, _event(), environ_base={"REMOTE_ADDR": "192.0.2.10"})
    assert external.status_code == 403
    app.config["EDGE_MAX_PAYLOAD_BYTES"] = 100
    assert _post(client, token, _event(message="x" * 300)).status_code == 413
    assert device.last_seen_at is None


def test_malformed_json_is_counted_as_safe_rejection(client, app):
    device, token = _device()
    response = client.post(
        "/edge/v1/telemetry", data="{bad-json",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    assert response.status_code == 400 and response.json["error"] == "json"
    session = db.session.scalar(db.select(EdgeSession).where(EdgeSession.edge_device_id == device.id))
    assert session.events_received == 1 and session.events_rejected == 1


def test_virtual_end_to_end_creates_hashed_evidence_and_normalized_events(client, app):
    device, token = _device()
    responses = [_post(client, token, event) for event in generate_events("normal")]
    assert all(response.status_code == 202 for response in responses)
    session = device.sessions[0]
    assert session.session_reference.startswith("EDGESESSION-")
    assert session.status == "Completed" and session.events_accepted == 10
    assert db.session.scalar(db.select(db.func.count(TelemetryRecord.id)).where(TelemetryRecord.edge_session_id == session.id)) == 10
    assert db.session.scalar(db.select(db.func.count(Evidence.id)).where(Evidence.case_id == device.assigned_case_id)) >= 1
    assert db.session.scalar(db.select(db.func.count(NormalizedEvent.id)).where(NormalizedEvent.case_id == device.assigned_case_id)) == 10
    assert all(row.evidence_id and row.normalized_event_id for row in session.telemetry)
    assert all(batch.sha256_hash == batch.evidence.sha256_hash for batch in session.batches)
    assert all(batch.session_id is None and batch.edge_session_id == session.id for batch in session.batches)


def test_duplicate_backward_and_gap_sequence_rules(client, app):
    device, token = _device()
    assert _post(client, token, _event(1, "device_started")).status_code == 202
    duplicate = _post(client, token, _event(1, "heartbeat"))
    backward = _post(client, token, _event(0, "heartbeat"))
    gap = _post(client, token, _event(3, "heartbeat"))
    assert duplicate.status_code == 422 and duplicate.json["error"] == "duplicate_sequence"
    assert backward.status_code == 422 and backward.json["error"] == "sequence"
    assert gap.status_code == 202 and gap.json["sequence_warning"] == "Missing sequence 2"
    session = device.sessions[0]
    assert session.events_received == 4 and session.events_rejected == 2
    assert session.duplicate_events == 1 and session.sequence_gap_count == 1


def test_lower_sequence_is_replay_but_correct_device_restart_opens_new_session(client, app):
    device, token = _device()
    _post(client, token, _event(1, "device_started"))
    _post(client, token, _event(2))
    replay = _post(client, token, _event(1))
    restart = _post(client, token, _event(1, "device_started", device_uptime_ms=200))
    assert replay.status_code == 422 and replay.json["error"] == "out_of_order_sequence"
    assert restart.status_code == 202
    assert db.session.scalar(db.select(db.func.count(EdgeSession.id)).where(EdgeSession.edge_device_id == device.id)) == 2


def test_token_rotation_and_revocation_invalidate_credentials(client, app):
    device, old_token = _device()
    new_token = rotate_token(device)
    assert _post(client, old_token, _event()).status_code == 401
    assert _post(client, new_token, _event()).status_code == 202
    revoke_device(device)
    assert _post(client, new_token, _event(2)).status_code == 403


def test_status_thresholds_are_trusted_gateway_projections(app):
    device, _ = _device()
    now = datetime.now(timezone.utc)
    assert connection_status(device, now) == "Provisioned"
    device.last_seen_at = now - timedelta(seconds=20)
    assert connection_status(device, now) == "Connected"
    device.last_seen_at = now - timedelta(seconds=60)
    assert connection_status(device, now) == "Idle"
    device.last_seen_at = now - timedelta(seconds=121)
    assert connection_status(device, now) == "Offline"


def test_exports_are_secret_path_free_and_csv_neutralized(app):
    device, token = _device()
    ingest_telemetry(device, _event(message="=synthetic formula-like value"))
    session = device.sessions[0]
    document = session_document(session)
    serialized = json.dumps(document)
    csv_data = session_csv(session)
    assert token not in serialized and "token_hash" not in serialized and "stored_filename" not in serialized
    assert "'=synthetic formula-like value" in csv_data


def test_fake_serial_agent_forwards_same_protocol_without_com_port():
    config = AgentConfig("http://127.0.0.1:5077/edge/v1/telemetry", "not-logged", None, 115200, 1)
    seen = []

    class Response:
        def __enter__(self): return self
        def __exit__(self, *_): return False
        def read(self): return json.dumps({"accepted": True, "sequence": 1}).encode()

    def opener(request, timeout):
        seen.append(json.loads(request.data))
        return Response()

    frame = encode_line(_event()).strip()
    results = EdgeAgent(config, opener=opener).run_transport(FakeSerialTransport([frame]))
    assert results[0]["accepted"] is True and seen == [_event()]


def test_serial_transport_requires_explicit_port():
    with pytest.raises(ValueError):
        SerialTransport("")


def test_admin_ui_and_security_audit_surface(client, app):
    device, _ = _device()
    assert client.get("/edge/devices").status_code == 200
    assert client.get("/edge/devices/new").status_code == 200
    detail = client.get(f"/edge/devices/{device.id}")
    assert detail.status_code == 200 and b"Monitoring only" not in detail.data
    assert b"Physical Hardware Validation" not in detail.data
    assert db.session.scalar(db.select(db.func.count(SecurityAuditLog.id))) >= 1


def test_cross_case_user_cannot_enumerate_edge_device(app):
    device, _ = _device()
    other = _research_case("Assigned user case")
    investigator = User(username="phase15-user", display_name="Phase 15 User", role="Investigator", is_active=True)
    investigator.set_password("Harbor Quartz 72! Beacon")
    db.session.add(investigator); db.session.flush()
    db.session.add(CaseAssignment(case_id=other.id, user_id=investigator.id, access_level="Owner", assigned_by_id=_admin().id))
    db.session.commit()
    role_client = app.test_client()
    assert role_client.post("/auth/login", data={"username": investigator.username, "password": "Harbor Quartz 72! Beacon"}).status_code == 302
    assert role_client.get(f"/edge/devices/{device.id}").status_code == 404
    assert role_client.post("/edge/devices/new", data={}).status_code == 403


def test_only_machine_endpoint_bypasses_browser_csrf(tmp_path):
    application = create_app({
        "TESTING": True,
        "WTF_CSRF_ENABLED": True,
        "RATELIMIT_ENABLED": False,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'csrf-edge.db').as_posix()}",
        "UPLOAD_FOLDER": str(tmp_path / "uploads"),
    })
    with application.app_context():
        db.create_all()
        user = User(username="csrf-admin", display_name="CSRF Admin", role="Administrator", is_active=True)
        user.set_password("Harbor Quartz 73! Beacon")
        db.session.add(user); db.session.commit()
        browser = application.test_client()
        assert browser.post("/edge/v1/telemetry", json=_event()).status_code == 401
        assert browser.post("/auth/login", data={"username": "csrf-admin", "password": "Harbor Quartz 73! Beacon"}).status_code == 400
        db.session.remove(); db.drop_all(); db.engine.dispose()


def test_machine_endpoint_enforces_per_device_rate_limit(tmp_path):
    application = create_app({
        "TESTING": True,
        "RATELIMIT_ENABLED": True,
        "EDGE_RATE_LIMIT": "2 per minute",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'rate-edge.db').as_posix()}",
        "UPLOAD_FOLDER": str(tmp_path / "uploads"),
    })
    with application.app_context():
        db.create_all()
        case = _research_case("Rate-limited synthetic edge case")
        device, token = provision_device({
            "display_name": "Rate Limit Virtual Device",
            "hardware_type": "Virtual Device",
            "transport": "Virtual",
            "assigned_case_id": str(case.id),
        }, None)
        machine = application.test_client()
        assert _post(machine, token, _event(1, "device_started")).status_code == 202
        assert _post(machine, token, _event(2)).status_code == 202
        limited = _post(machine, token, _event(3))
        assert limited.status_code == 429 and limited.json["error"] == "rate_limit"
        db.session.remove(); db.drop_all(); db.engine.dispose()


def test_edge_report_context_is_explicitly_synthetic_and_physical_pending(app):
    from app.reports.context_builder import build_context
    from app.reports.section_builders import build_sections
    from app.reports.services import create_configuration

    device, _ = _device("ESP32 Synthetic IoMT Device")
    configuration = create_configuration(device.assigned_case, {
        "report_title": "Optional Edge Lab Report",
        "report_type": "Full Forensic Investigation Report",
        "purpose": "Synthetic edge validation",
    })
    context = build_context(device.assigned_case, configuration)
    executive = next(item for item in build_sections(context, configuration) if item["key"] == "executive_summary")
    assert context["edge_sources"][0]["reference"] == device.edge_reference
    assert "Physical Hardware Validation: PENDING" in executive["data"]["text"]
    assert "Not Physically Tested" in executive["data"]["text"]


def test_complete_virtual_forensic_workflow_reuses_existing_engines(client, app):
    from app.claims.services import create_claim, run_verification
    from app.detection.services import run_detection
    from app.evidence.services import verify_evidence_integrity
    from app.reports.services import create_configuration, generate_report
    from app.timeline.services import build_timeline

    device, token = _device()
    assert all(_post(client, token, event).status_code == 202 for event in generate_events("auth"))
    evidence = db.session.scalars(
        db.select(Evidence).where(Evidence.case_id == device.assigned_case_id).order_by(Evidence.id)
    ).all()
    assert evidence and all(verify_evidence_integrity(item, "Phase 15 validation") == "Verified" for item in evidence)
    first_timeline = build_timeline(device.assigned_case)
    rebuilt_timeline = build_timeline(device.assigned_case)
    assert first_timeline.id != rebuilt_timeline.id and rebuilt_timeline.total_events == 10
    detection = run_detection(device.assigned_case)
    assert detection.findings_created >= 1
    authentication_event = db.session.scalar(
        db.select(NormalizedEvent).where(
            NormalizedEvent.case_id == device.assigned_case_id,
            NormalizedEvent.event_category == "Authentication",
        ).order_by(NormalizedEvent.id)
    )
    claim = create_claim(
        device.assigned_case,
        f"The account edge_demo_account had authentication activity from 10.255.0.10 at {authentication_event.event_timestamp.strftime('%Y-%m-%dT%H:%M:%SZ')}.",
        "Authentication", "Test Administrator", "Synthetic edge lab",
    )
    verification = run_verification(claim, "Test Administrator")
    assert verification.system_result == "Supported"
    configuration = create_configuration(device.assigned_case, {
        "report_title": "Virtual Edge Forensic Validation",
        "report_type": "Full Forensic Investigation Report",
        "purpose": "Synthetic virtual edge pipeline validation",
        "prepared_by": "Test Administrator",
    })
    report = generate_report(device.assigned_case, configuration)
    assert report.status == "Completed With Warnings"
    assert "synthetic edge-lab telemetry" in report.warning_summary.lower()
