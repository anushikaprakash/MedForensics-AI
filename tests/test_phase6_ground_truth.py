"""Phase 6 protected truth, integrity, leakage, lifecycle, and access tests."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

import pytest
from meridian_app import create_meridian_app

from app.digital_twin.foundation import MeridianDomain
from app.digital_twin.ground_truth import (
    GroundTruthError, PROHIBITED_TRUTH_FIELDS, assert_evidence_events_are_truth_free,
    canonical_manifest_bytes, manifest_digest, protected_manifest, verify_manifest,
)
from app.digital_twin.models import GroundTruthManifest
from app.digital_twin.normal_behavior import NormalBehaviourConfiguration
from app.digital_twin.run_management import create_normal_run, execute_normal_run
from app.digital_twin.scenario_engine import ScenarioConfiguration
from app.digital_twin.scenario_runs import create_scenario_run, execute_scenario_run, reproduce_scenario_run
from app.digital_twin.services import setup_demo_hospital
from app.extensions import db
from app.models import SecurityAuditLog, User


START = datetime(2026, 8, 1, 8, 0, tzinfo=timezone.utc)

@pytest.fixture
def app(tmp_path):
    application = create_meridian_app({"TESTING": True, "SECRET_KEY": "meridian-test", "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path/'meridian.db').as_posix()}", "UPLOAD_FOLDER": str(tmp_path/'meridian-data'), "WTF_CSRF_ENABLED": False})
    with application.app_context():
        db.create_all(); user=User(username="test-admin",display_name="Test Administrator",role="Administrator",is_active=True); user.set_password("Harbor Quartz 47! Beacon"); db.session.add(user); db.session.commit()
        yield application
        db.session.remove(); db.drop_all(); db.engine.dispose()


def _admin():
    return db.session.scalar(db.select(User).where(User.username == "test-admin"))


def _config(scenario="SCN-RANSOMWARE-001", seed=42, **kwargs):
    return ScenarioConfiguration(
        scenario, NormalBehaviourConfiguration(seed, START, timedelta(hours=1), "LOW"), **kwargs,
    )


def _run(scenario="SCN-RANSOMWARE-001", seed=42, **kwargs):
    hospital, _ = setup_demo_hospital(_admin())
    run = create_scenario_run(hospital, _config(scenario, seed, **kwargs), _admin())
    events = execute_scenario_run(run, _admin())
    return run, events, json.loads(run.ground_truth_manifest.truth_json)


def test_successful_scenario_creates_finalized_one_to_one_manifest(app):
    run, events, truth = _run()
    manifest = run.ground_truth_manifest
    assert manifest.status == "FINALIZED" and manifest.simulation_session_id == run.id
    assert manifest.scenario_id == run.scenario_code and manifest.scenario_version == run.scenario_version
    assert manifest.integrity_sha256 and len(manifest.integrity_sha256) == 64 and events
    assert db.session.scalar(db.select(db.func.count(GroundTruthManifest.id))) == 1


def test_normal_scenario_and_normal_baseline_have_control_truth(app):
    scenario, _, truth = _run("SCN-NORMAL-001")
    assert truth["truth_category"] == "NO_INTENTIONAL_CYBER_INCIDENT"
    assert "noise" in truth["interpretation"] and not truth["expected_anomaly_categories"]
    hospital = scenario.hospital
    run = create_normal_run(hospital, NormalBehaviourConfiguration(42, START, timedelta(hours=1), "LOW"), _admin())
    execute_normal_run(run, _admin())
    assert json.loads(run.ground_truth_manifest.truth_json)["truth_category"] == "NO_INTENTIONAL_CYBER_INCIDENT"


@pytest.mark.parametrize("scenario,category", [
    ("SCN-RANSOMWARE-001", "ABNORMAL_FILE_ACTIVITY"),
    ("SCN-EHR-ACCESS-001", "EHR_ACCESS_VOLUME_ANOMALY"),
    ("SCN-CREDENTIAL-001", "WORKSTATION_CONTEXT_ANOMALY"),
    ("SCN-DEVICE-001", "DEVICE_INTEGRITY_ANOMALY"),
    ("SCN-EXFILTRATION-001", "OUTBOUND_TRANSFER_VOLUME_ANOMALY"),
])
def test_scenario_truth_declares_safe_expected_categories(app, scenario, category):
    run, _, truth = _run(scenario)
    assert category in truth["expected_anomaly_categories"]
    assert truth["scenario_id"] == scenario
    if scenario == "SCN-DEVICE-001":
        assert truth["affected_synthetic_entities"]["devices"]
    if scenario == "SCN-EXFILTRATION-001":
        assert "no data left" in truth["interpretation"]


def test_credential_truth_references_synthetic_account_and_workstation(app):
    _, _, truth = _run("SCN-CREDENTIAL-001")
    assert truth["affected_synthetic_entities"]["users"]
    assert truth["affected_synthetic_entities"]["workstations"]


def test_insider_truth_separates_simulation_intent_from_forensic_intent(app):
    _, _, truth = _run("SCN-INSIDER-001")
    assert "intent or guilt is not established" in truth["interpretation"]


def test_network_truth_does_not_claim_exploitation(app):
    _, _, truth = _run("SCN-NETWORK-001")
    assert "no exploit" in truth["interpretation"]


def test_ambiguous_truth_supports_cautious_conclusion(app):
    _, _, truth = _run("SCN-AMBIGUOUS-001")
    assert truth["ambiguity"] is True
    assert "definitive incident classification is unsupported" in truth["interpretation"]


def test_conflicting_truth_retains_explicit_source_contradictions(app):
    _, _, truth = _run("SCN-CONFLICT-001")
    assert len(truth["deliberate_conflicts"]) == 2
    assert "uncertainty is expected" in truth["interpretation"]


@pytest.mark.parametrize("scenario", [
    "SCN-RANSOMWARE-001", "SCN-EHR-ACCESS-001", "SCN-CREDENTIAL-001",
    "SCN-INSIDER-001", "SCN-NETWORK-001", "SCN-DEVICE-001",
    "SCN-EXFILTRATION-001", "SCN-AMBIGUOUS-001", "SCN-CONFLICT-001",
])
def test_manifest_references_only_real_domain_entities_and_sources(app, scenario):
    run, _, truth = _run(scenario)
    domain = MeridianDomain(run.hospital).manifest()
    entities = truth["affected_synthetic_entities"]
    assert set(entities["users"]) <= {row["id"] for row in domain["users"]}
    assert set(entities["systems"]) <= {row["id"] for row in domain["systems"]}
    assert set(entities["workstations"]) <= {row["id"] for row in domain["workstations"]}
    assert set(entities["devices"]) <= {row["id"] for row in domain["devices"]}


def test_strong_recursive_target_leakage_firewall(app):
    run, events, truth = _run("SCN-RANSOMWARE-001")
    assert_evidence_events_are_truth_free(events)
    serialized = json.dumps(events, default=str).lower()
    assert truth["truth_category"].lower() not in serialized
    assert truth["interpretation"].lower() not in serialized
    poisoned = [{"metadata": {"nested": {"expected-label": "answer"}}}]
    with pytest.raises(GroundTruthError, match="Prohibited truth field"):
        assert_evidence_events_are_truth_free(poisoned)
    assert "expected_label" in PROHIBITED_TRUTH_FIELDS


def test_feature_input_adapter_rejects_manifest_or_arbitrary_truth_fields(app):
    from self_ai.src.inference.input_adapter import InferenceInputError, adapt_event
    event = {"event_timestamp": START.isoformat(), "event_category": "Authentication",
             "severity": "Medium", "description": "Observable synthetic event",
             "ground_truth": {"truth_category": "SECRET"}}
    with pytest.raises(InferenceInputError, match="unsupported fields"):
        adapt_event(event)


def test_canonical_hash_is_stable_sensitive_and_reproducible(app):
    run, _, truth = _run()
    reordered = dict(reversed(list(truth.items())))
    assert canonical_manifest_bytes(truth) == canonical_manifest_bytes(reordered)
    assert manifest_digest(truth) == manifest_digest(reordered) == run.ground_truth_manifest.integrity_sha256
    changed = {**truth, "interpretation": truth["interpretation"] + " changed"}
    assert manifest_digest(changed) != manifest_digest(truth)
    other, _, other_truth = _run(seed=42)
    assert manifest_digest(truth) == manifest_digest(other_truth)


def test_reproduced_events_match_and_manifest_remains_verified(app):
    run, _, _ = _run()
    assert reproduce_scenario_run(run, _admin())["matches"]
    assert verify_manifest(run.ground_truth_manifest, _admin())


def test_finalized_manifest_cannot_be_casually_modified(app):
    run, _, _ = _run()
    run.ground_truth_manifest.truth_json = "{}"
    with pytest.raises(ValueError, match="immutable"):
        db.session.commit()
    db.session.rollback()


def test_failed_run_discards_draft_and_creates_no_orphan(app):
    hospital, _ = setup_demo_hospital(_admin())
    run = create_scenario_run(hospital, _config("SCN-NETWORK-001"), _admin())
    def fail(_config, _domain):
        raise RuntimeError("generator failure")
    from app.digital_twin.run_management import SimulationRunError
    with pytest.raises(SimulationRunError):
        execute_scenario_run(run, _admin(), generator=fail)
    db.session.refresh(run)
    assert run.status == "Failed" and run.ground_truth_manifest is None
    assert db.session.scalar(db.select(db.func.count(GroundTruthManifest.id))) == 0


def test_protected_service_denies_investigator_and_allows_evaluation_roles(app):
    run, _, _ = _run()
    investigator = User(username="blind-investigator", display_name="Blind Investigator", role="Investigator", is_active=True)
    investigator.set_password("Safe test password 42!")
    reviewer = User(username="reviewer", display_name="Research Reviewer", role="Reviewer", is_active=True)
    reviewer.set_password("Safe test password 43!")
    db.session.add_all([investigator, reviewer]); db.session.commit()
    with pytest.raises(PermissionError):
        protected_manifest(run.ground_truth_manifest, investigator)
    assert protected_manifest(run.ground_truth_manifest, reviewer)["content"]["scenario_id"] == run.scenario_code


def test_routes_are_authenticated_and_truth_is_role_protected(app, unauthenticated_client):
    run, _, _ = _run()
    path = f"/digital-twin/sessions/{run.id}/ground-truth"
    assert unauthenticated_client.get(path).status_code == 302
    investigator = User(username="route-investigator", display_name="Route Investigator", role="Investigator", is_active=True)
    investigator.set_password("Safe route password 42!")
    db.session.add(investigator); db.session.commit()
    client = app.test_client(); client.post("/auth/login", data={"username": investigator.username, "password": "Safe route password 42!"})
    assert client.get(path).status_code == 403
    admin_client = app.test_client()
    with admin_client.session_transaction() as session:
        session["_user_id"] = str(_admin().id); session["_fresh"] = True
        session["session_version"] = _admin().session_version
        session["last_activity"] = datetime.now(timezone.utc).timestamp()
    from flask import g
    g.pop("_login_user", None)
    response = admin_client.get(path)
    assert response.status_code == 200 and response.get_json()["integrity_sha256"]
    assert admin_client.get(path + "/verify").get_json()["verified"] is True


def test_truth_audit_events_do_not_contain_payload(app):
    run, _, truth = _run()
    protected_manifest(run.ground_truth_manifest, _admin())
    verify_manifest(run.ground_truth_manifest, _admin())
    logs = db.session.scalars(db.select(SecurityAuditLog).where(SecurityAuditLog.target_type == "GroundTruthManifest")).all()
    serialized = " ".join((row.details or "") for row in logs)
    assert {"Ground-truth manifest created", "Ground-truth manifest finalized", "Ground truth viewed", "Ground-truth manifest verified"} <= {row.action for row in logs}
    assert truth["interpretation"] not in serialized and "expected_anomaly_categories" not in serialized


def test_cli_inspects_verifies_and_checks_leakage(app):
    run, _, _ = _run()
    runner = app.test_cli_runner()
    shown = runner.invoke(args=["show-ground-truth", run.session_reference])
    verified = runner.invoke(args=["verify-ground-truth", run.session_reference])
    leakage = runner.invoke(args=["check-scenario-leakage", run.session_reference])
    assert shown.exit_code == verified.exit_code == leakage.exit_code == 0
    assert json.loads(verified.output)["verified"] is True
    assert json.loads(leakage.output)["truth_fields_found"] == 0


def test_phase6_migration_upgrades_fresh_database(tmp_path):
    from flask_migrate import upgrade
    from app import create_app
    database_path = tmp_path / "phase6-migration.db"
    application = create_app({"TESTING": True, "SECRET_KEY": "migration-test",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path.as_posix()}",
        "UPLOAD_FOLDER": str(tmp_path / "uploads"), "WTF_CSRF_ENABLED": False})
    migrations = Path(__file__).resolve().parents[1] / "migrations"
    with application.app_context():
        upgrade(directory=str(migrations), revision="e18a20260902")
        columns = {row[1] for row in db.session.execute(db.text("PRAGMA table_info(ground_truth_manifests)"))}
        revision = db.session.execute(db.text("SELECT version_num FROM alembic_version")).scalar_one()
        assert {"simulation_session_id", "truth_json", "integrity_sha256", "status"} <= columns
        assert revision == "e18a20260902"
        db.engine.dispose()
