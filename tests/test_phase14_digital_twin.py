"""Phase 14 synthetic hospital digital-twin validation."""

import hashlib
import json

import pytest
from meridian_app import create_meridian_app
from app.extensions import db
from app.models import User

from app.digital_twin.exporters import export_csv, export_json, export_manifest
from app.digital_twin.foundation import hospital_foundation, validate_foundation
from app.digital_twin.models import DigitalTwinHospital, IngestionBatch, SimulationSession, TelemetryRecord
from app.digital_twin.network import topology_for
from app.digital_twin.registry import SCENARIOS
from app.digital_twin.services import (
    advance_session, create_session, ingest_pending, pause_session, replay_session,
    resume_session, setup_demo_hospital, stop_session,
)
from app.digital_twin.telemetry import generate_telemetry
from app.digital_twin.validators import DigitalTwinValidationError, validate_private_ip, validate_session_options
from app.extensions import db
from app.models import Case, CaseAssignment, DetectionRun, Evidence, NormalizedEvent, SecurityAuditLog, TimelineRun, User
from app.version import APP_VERSION

@pytest.fixture
def app(tmp_path):
    application = create_meridian_app({"TESTING": True, "SECRET_KEY": "meridian-test", "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path/'meridian.db').as_posix()}", "UPLOAD_FOLDER": str(tmp_path/'meridian-data'), "WTF_CSRF_ENABLED": False})
    with application.app_context():
        db.create_all(); user=User(username="test-admin",display_name="Test Administrator",role="Administrator",is_active=True); user.set_password("Harbor Quartz 47! Beacon"); db.session.add(user); db.session.commit()
        yield application
        db.session.remove(); db.drop_all(); db.engine.dispose()


def _admin():
    return db.session.scalar(db.select(User).where(User.username == "test-admin"))


def _options(code="SIM-NORMAL-001", **overrides):
    values = {
        "scenario_code": code, "speed_multiplier": "Instant", "random_seed": 42,
        "batch_size": 10, "auto_ingest": True, "auto_parse": True,
        "auto_timeline": False, "auto_detection": False,
    }
    values.update(overrides)
    return values


def _session(app, code="SIM-NORMAL-001", **overrides):
    hospital, _ = setup_demo_hospital(_admin())
    return create_session(hospital, _options(code, **overrides), _admin())


def test_setup_hospital_is_idempotent_and_bounded(app):
    first, created = setup_demo_hospital(_admin())
    second, created_again = setup_demo_hospital(_admin())
    assert created is True and created_again is False and first.id == second.id
    assert first.twin_reference.startswith("DT-") and first.name == "Meridian Care Hospital Digital Twin"
    assert len(first.systems) == 10 and len(first.devices) == 5 and first.status == "Ready"
    assert all(item.ip_address.startswith("10.10.") for item in first.systems + first.devices)


def test_topology_contains_five_private_zones_and_no_active_network_data(app):
    hospital, _ = setup_demo_hospital(_admin())
    topology = topology_for(hospital)
    assert {item["cidr"] for item in topology["zones"]} == {
        "10.10.10.0/24", "10.10.20.0/24", "10.10.30.0/24", "10.10.40.0/24", "10.10.50.0/24",
    }
    assert "no network discovery" in topology["notice"].lower()


def test_foundation_is_deterministic_synthetic_and_references_are_valid(app):
    hospital, _ = setup_demo_hospital(_admin())
    first = hospital_foundation(hospital)
    second = hospital_foundation(hospital)
    assert first == second
    assert first["fictional"] is True and first["external_connections"] is False
    identifiers = [row["id"] for key in ("networks", "workstations", "users") for row in first[key]]
    assert len(identifiers) == len(set(identifiers))
    assert all(row["id"].startswith("USER-") for row in first["users"])
    assert all(row.network_zone == "Medical Device Network" for row in hospital.devices)
    assert all(json.loads(row.metadata_json)["synthetic"] is True for row in hospital.systems + hospital.devices)
    validate_foundation(
        system_names={row.name for row in hospital.systems},
        device_zones={row.network_zone for row in hospital.devices},
    )


def test_foundation_relationships_resolve_to_workstations_networks_and_systems(app):
    hospital, _ = setup_demo_hospital(_admin())
    foundation = hospital_foundation(hospital)
    workstation_ids = {row["id"] for row in foundation["workstations"]}
    network_names = {row["name"] for row in foundation["networks"]}
    system_names = {row.name for row in hospital.systems}
    assert all(set(user.get("workstations", ())) <= workstation_ids for user in foundation["users"])
    assert all(row["network"] in network_names for row in foundation["workstations"])
    assert all(set(row["systems"]) <= system_names for row in foundation["workstations"])


@pytest.mark.parametrize("code", sorted(SCENARIOS))
def test_every_scenario_is_deterministic(app, code):
    hospital, _ = setup_demo_hospital(_admin())
    one = generate_telemetry(hospital, code, 73)
    two = generate_telemetry(hospital, code, 73)
    assert one == two and one
    assert all(item["payload"]["synthetic"] is True for item in one)


def test_different_seeds_change_generated_telemetry(app):
    hospital, _ = setup_demo_hospital(_admin())
    assert generate_telemetry(hospital, "SIM-AUTH-001", 1) != generate_telemetry(hospital, "SIM-AUTH-001", 2)


def test_private_ip_and_options_reject_unsafe_values(app):
    with pytest.raises(DigitalTwinValidationError):
        validate_private_ip("8.8.8.8")
    with pytest.raises(DigitalTwinValidationError):
        validate_session_options(_options(batch_size=11))
    with pytest.raises(DigitalTwinValidationError):
        validate_session_options(_options(speed_multiplier="Real time"))


def test_normal_session_runs_ingests_hashes_and_parses(app):
    session = _session(app)
    advance_session(session, _admin())
    assert session.status == "Completed" and session.generated_event_count == 7
    assert session.ingested_event_count == 7 and session.case.is_research_case is True
    assert db.session.scalar(db.select(db.func.count(Evidence.id)).where(Evidence.case_id == session.case_id)) >= 1
    assert db.session.scalar(db.select(db.func.count(NormalizedEvent.id)).where(NormalizedEvent.case_id == session.case_id)) == 7
    assert all(batch.sha256_hash == batch.evidence.sha256_hash for batch in session.batches)
    assert all(row.evidence_id and row.normalized_event_id for row in session.telemetry)


def test_ransomware_pipeline_builds_timeline_and_findings(app):
    session = _session(app, "SIM-RANSOM-001", auto_timeline=True, auto_detection=True)
    advance_session(session, _admin())
    timeline = db.session.scalar(db.select(TimelineRun).where(TimelineRun.case_id == session.case_id, TimelineRun.is_current.is_(True)))
    detection = db.session.scalar(db.select(DetectionRun).where(DetectionRun.case_id == session.case_id, DetectionRun.is_current.is_(True)))
    assert timeline and timeline.total_events == session.generated_event_count
    assert detection and detection.findings_created >= 3
    assert "RANSOM-001" in {finding.rule_id for finding in detection.findings}


def test_claim_verification_uses_digital_twin_events(app):
    from app.claims.services import create_claim, run_verification
    session = _session(app, "SIM-AUTH-001")
    advance_session(session, _admin())
    claim = create_claim(session.case, "Repeated failed authentication occurred before the successful login.", "Event Sequence", "Test Administrator", "Synthetic digital twin")
    verification = run_verification(claim, "Test Administrator")
    assert verification.status.startswith("Completed")
    assert verification.system_result in {"Supported", "Partially Supported", "Contradicted", "Insufficient Evidence", "Unable to Determine"}
    assert verification.record_links
    assert all(link.reference_id for link in verification.record_links)


def test_lifecycle_and_batch_audit_events_are_recorded(app):
    session = _session(app, speed_multiplier="1x", auto_ingest=False)
    advance_session(session, _admin())
    stop_session(session, _admin())
    actions = set(db.session.scalars(db.select(SecurityAuditLog.action)).all())
    assert {"Simulation session created", "Simulation started", "Evidence batches generated", "Simulation stopped"} <= actions


def test_manual_ingestion_stays_queued_until_requested(app):
    session = _session(app, auto_ingest=False)
    advance_session(session, _admin())
    assert session.ingested_event_count == 0
    assert all(row.ingestion_status == "Queued" for row in session.telemetry)
    ingest_pending(session, _admin())
    assert session.ingested_event_count == session.generated_event_count


def test_pause_resume_and_stop_work_without_sleep(app):
    session = _session(app, speed_multiplier="1x", auto_ingest=False)
    advance_session(session, _admin())
    assert session.status == "Running" and session.generated_event_count == 1
    pause_session(session, _admin())
    assert session.status == "Paused"
    resume_session(session, _admin())
    assert session.status == "Running" and session.generated_event_count == 2
    stop_session(session, _admin())
    assert session.status == "Stopped"


def test_replay_preserves_original_and_links_new_session(app):
    source = _session(app)
    advance_session(source, _admin())
    original_hashes = [batch.sha256_hash for batch in source.batches]
    replay = replay_session(source, _admin())
    assert replay.id != source.id and replay.parent_session_id == source.id
    assert replay.random_seed == source.random_seed and replay.case_id != source.case_id
    assert [batch.sha256_hash for batch in source.batches] == original_hashes


def test_exports_are_hashed_traceable_and_path_neutral(app):
    session = _session(app)
    advance_session(session, _admin())
    json_bytes, csv_bytes = export_json(session), export_csv(session)
    manifest = json.loads(export_manifest(session))
    assert manifest["artifacts"]["json"]["sha256"] == hashlib.sha256(json_bytes).hexdigest()
    assert manifest["artifacts"]["csv"]["sha256"] == hashlib.sha256(csv_bytes).hexdigest()
    assert b"Simulation Session -> Telemetry Record" in export_manifest(session)
    assert b"stored_filename" not in json_bytes and b"C:\\" not in json_bytes
    assert manifest["application_version"] == APP_VERSION
    assert manifest["event_count"] == session.generated_event_count


def test_investigator_session_gets_owner_assignment(app):
    investigator = User(username="phase14-investigator", display_name="Phase 14 Investigator", role="Investigator", is_active=True)
    investigator.set_password("Harbor Quartz 48! Beacon")
    db.session.add(investigator); db.session.commit()
    hospital, _ = setup_demo_hospital(_admin())
    session = create_session(hospital, _options(), investigator)
    assignment = db.session.scalar(db.select(CaseAssignment).where(CaseAssignment.case_id == session.case_id, CaseAssignment.user_id == investigator.id))
    assert assignment and assignment.access_level == "Owner"


def test_dashboard_requires_authentication(unauthenticated_client):
    response = unauthenticated_client.get("/digital-twin")
    assert response.status_code == 302 and "/login" in response.location


def test_admin_can_setup_and_view_dashboard(client, app):
    response = client.post("/digital-twin/setup", follow_redirects=True)
    assert response.status_code == 200 and b"Simulation Configuration" in response.data
    assert db.session.scalar(db.select(db.func.count(DigitalTwinHospital.id))) == 1
    dashboard = client.get("/digital-twin")
    assert b"does not represent or connect to a real healthcare institution" in dashboard.data
    assert b"Synthetic users" in dashboard.data and b"Workstations" in dashboard.data


def test_topology_system_device_live_and_export_routes(client, app):
    hospital, _ = setup_demo_hospital(_admin())
    session = create_session(hospital, _options(), _admin())
    advance_session(session, _admin())
    assert client.get("/digital-twin").status_code == 200
    assert client.get(f"/digital-twin/{hospital.id}/topology").status_code == 200
    assert client.get(f"/digital-twin/{hospital.id}/systems/{hospital.systems[0].id}").status_code == 200
    assert client.get(f"/digital-twin/{hospital.id}/devices/{hospital.devices[0].id}").status_code == 200
    assert client.get(f"/digital-twin/systems/{hospital.systems[0].id}").status_code == 302
    assert client.get(f"/digital-twin/devices/{hospital.devices[0].id}").status_code == 302
    live = client.get(f"/digital-twin/{hospital.id}/live?session_id={session.id}")
    assert live.status_code == 200 and b"Simulation Result" in live.data
    assert client.get(f"/digital-twin/sessions/{session.id}/export.json").status_code == 200


def test_state_and_exports_require_case_assignment(app):
    session = _session(app)
    advance_session(session, _admin())
    investigator = User(username="unassigned-phase14", display_name="Unassigned", role="Investigator", is_active=True)
    investigator.set_password("Harbor Quartz 50! Beacon")
    db.session.add(investigator); db.session.commit()
    role_client = app.test_client()
    assert role_client.post("/auth/login", data={"username": investigator.username, "password": "Harbor Quartz 50! Beacon"}).status_code == 302
    assert role_client.get(f"/digital-twin/sessions/{session.id}/state.json").status_code == 404
    assert role_client.get(f"/digital-twin/sessions/{session.id}/export.json").status_code == 404


def test_reviewer_cannot_mutate_simulation(app):
    reviewer = User(username="phase14-reviewer", display_name="Reviewer", role="Reviewer", is_active=True)
    reviewer.set_password("Harbor Quartz 49! Beacon")
    db.session.add(reviewer); db.session.commit()
    hospital, _ = setup_demo_hospital(_admin())
    role_client = app.test_client()
    login = role_client.post("/auth/login", data={"username": reviewer.username, "password": "Harbor Quartz 49! Beacon"})
    assert login.status_code == 302
    response = role_client.post(f"/digital-twin/{hospital.id}/control", data={"action": "start"})
    assert response.status_code == 403, response.location


def test_report_warning_is_visible_in_phase14_case(app):
    from app.reports.services import create_configuration
    from app.reports.context_builder import build_context
    from app.reports.section_builders import build_sections
    session = _session(app)
    configuration = create_configuration(session.case, {"report_title": "Synthetic Twin Report", "report_type": "Full Forensic Investigation Report", "purpose": "Synthetic test"})
    sections = build_sections(build_context(session.case, configuration), configuration)
    executive = next(item for item in sections if item["key"] == "executive_summary")
    assert "SYNTHETIC DIGITAL TWIN EVIDENCE" in executive["data"]["text"]
    assert "does not represent a real hospital incident" in session.case.description


def test_case_delete_preserves_no_orphaned_session_reference(app):
    session = _session(app)
    case = db.session.get(Case, session.case_id)
    db.session.delete(case); db.session.commit()
    db.session.refresh(session)
    assert session.case_id is None
