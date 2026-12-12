"""Phase 8 Digital Twin integration with real case/evidence preservation."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from meridian_app import create_meridian_app

from app.cases.services import create_case
from app.digital_twin.case_integration import (
    DigitalTwinImportError, attach_simulation_to_case, create_case_from_simulation,
    import_status,
)
from app.digital_twin.evidence_generation import generate_evidence_artifacts, load_artifact_manifest, run_artifact_directory
from app.digital_twin.models import EvidenceArtifactImport
from app.digital_twin.normal_behavior import NormalBehaviourConfiguration
from app.digital_twin.scenario_engine import ScenarioConfiguration
from app.digital_twin.scenario_runs import create_scenario_run, execute_scenario_run
from app.digital_twin.services import setup_demo_hospital
from app.evidence.services import evidence_path, sha256_file
from app.extensions import db
from app.models import Case, CaseAssignment, Evidence, EvidenceAuditLog, NormalizedEvent, SecurityAuditLog, User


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


def _run(scenario="SCN-NORMAL-001", generate=True):
    hospital, _ = setup_demo_hospital(_admin())
    normal = NormalBehaviourConfiguration(42, START, timedelta(hours=1), "LOW")
    run = create_scenario_run(hospital, ScenarioConfiguration(scenario, normal), _admin())
    execute_scenario_run(run, _admin())
    if generate:
        generate_evidence_artifacts(run, _admin())
    return run


def _case(title="Existing Synthetic Investigation"):
    case = create_case(title=title, hospital_name="Meridian Care Hospital (Synthetic)",
                       incident_type="Other", description="Synthetic test", status="Open",
                       priority="Medium", investigator_name="Test Administrator")
    db.session.flush()
    db.session.add(CaseAssignment(case_id=case.id, user_id=_admin().id, access_level="Owner", assigned_by_id=_admin().id))
    db.session.commit()
    return case


def test_strong_end_to_end_creates_real_case_and_preserved_evidence(app):
    run = _run()
    manifest = load_artifact_manifest(run.session_reference)
    result = create_case_from_simulation(run, _admin())
    case = db.session.get(Case, result["case_id"])
    evidence = db.session.scalars(db.select(Evidence).where(Evidence.case_id == case.id).order_by(Evidence.id)).all()
    links = db.session.scalars(db.select(EvidenceArtifactImport).where(EvidenceArtifactImport.case_id == case.id)).all()
    assert case.case_number.startswith("MF-2026-") and result["case_created"] is True
    assert result["artifacts_requested"] == result["artifacts_imported"] == len(manifest["artifacts"])
    assert len(evidence) == len(links) == len(manifest["artifacts"])
    expected = {row["artifact_id"]: row for row in manifest["artifacts"]}
    for link in links:
        item = link.evidence
        source = run_artifact_directory(run.session_reference) / link.generated_filename
        assert evidence_path(item).read_bytes() == source.read_bytes()
        assert item.sha256_hash == link.artifact_sha256 == expected[link.artifact_id]["content_sha256"]
        assert sha256_file(evidence_path(item)) == item.sha256_hash
        assert item.integrity_status == "Verified" and item.is_original
    assert db.session.scalar(db.select(db.func.count(NormalizedEvent.id))) == 0


def test_case_uses_existing_service_sequence_owner_and_blinded_defaults(app):
    run = _run("SCN-RANSOMWARE-001")
    result = create_case_from_simulation(run, _admin())
    case = db.session.get(Case, result["case_id"])
    assignment = db.session.scalar(db.select(CaseAssignment).where(CaseAssignment.case_id == case.id))
    text = f"{case.title} {case.description}".lower()
    assert case.case_number.startswith("MF-") and assignment.access_level == "Owner"
    assert run.session_reference.lower() in text and "ransomware" not in text and run.scenario_code.lower() not in text
    assert case.incident_type == "Other" and case.hospital_name.endswith("(Synthetic)")


def test_user_supplied_scenario_reveal_in_case_text_is_rejected(app):
    run = _run("SCN-RANSOMWARE-001")
    with pytest.raises(DigitalTwinImportError, match="must not reveal"):
        create_case_from_simulation(run, _admin(), title="Ransomware-Like Incident")


def test_existing_case_import_creates_no_second_case(app):
    run = _run()
    case = _case()
    before = db.session.scalar(db.select(db.func.count(Case.id)))
    result = attach_simulation_to_case(run, case, _admin())
    assert result["case_created"] is False and result["case_id"] == case.id
    assert db.session.scalar(db.select(db.func.count(Case.id))) == before
    assert db.session.scalar(db.select(db.func.count(Evidence.id)).where(Evidence.case_id == case.id)) == result["artifacts_imported"]


def test_duplicate_same_case_is_skipped_but_cross_case_import_is_allowed(app):
    run = _run()
    first_case, second_case = _case("First"), _case("Second")
    first = attach_simulation_to_case(run, first_case, _admin())
    duplicate = attach_simulation_to_case(run, first_case, _admin())
    cross_case = attach_simulation_to_case(run, second_case, _admin())
    assert duplicate["status"] == "ALREADY_IMPORTED" and duplicate["artifacts_imported"] == 0
    assert duplicate["artifacts_skipped"] == first["artifacts_imported"]
    assert cross_case["artifacts_imported"] == first["artifacts_imported"]


def test_safe_provenance_is_queryable_without_ground_truth(app):
    run = _run("SCN-RANSOMWARE-001")
    result = create_case_from_simulation(run, _admin())
    link = db.session.scalar(db.select(EvidenceArtifactImport).where(EvidenceArtifactImport.case_id == result["case_id"]))
    item = link.evidence
    ordinary = f"{item.original_filename} {item.source_system} {item.description} {item.notes}".lower()
    protected = run.ground_truth_manifest.truth_json.lower()
    assert run.session_reference.lower() in ordinary and "meridian digital twin" in ordinary
    assert run.scenario_code.lower() not in ordinary and "ransomware-like" not in ordinary
    assert protected not in ordinary and "expected_anomaly_categories" not in ordinary
    assert link.session.ground_truth_manifest.id == run.ground_truth_manifest.id


def test_initial_custody_record_has_real_actor_and_import_context(app):
    run = _run()
    result = create_case_from_simulation(run, _admin())
    item = db.session.get(Evidence, result["evidence"][0]["evidence_id"])
    custody = db.session.scalar(db.select(EvidenceAuditLog).where(EvidenceAuditLog.evidence_id == item.id).order_by(EvidenceAuditLog.id))
    assert custody.action == "Uploaded" and custody.actor == _admin().display_name
    assert "Synthetic artifact" in custody.details and run.session_reference in custody.details


def test_tampered_artifact_is_rejected_audited_and_not_ingested(app):
    run = _run()
    manifest = load_artifact_manifest(run.session_reference)
    path = run_artifact_directory(run.session_reference) / manifest["artifacts"][0]["filename"]
    path.write_bytes(path.read_bytes() + b"tampered")
    with pytest.raises(DigitalTwinImportError, match="integrity verification failed"):
        create_case_from_simulation(run, _admin())
    assert db.session.scalar(db.select(db.func.count(Evidence.id))) == 0
    audit = db.session.scalar(db.select(SecurityAuditLog).where(SecurityAuditLog.action == "Digital Twin artifact pre-ingestion hash mismatch"))
    assert audit and audit.outcome == "Failed" and run.scenario_code not in (audit.details or "")


def test_incomplete_run_or_missing_artifacts_are_rejected(app):
    hospital, _ = setup_demo_hospital(_admin())
    normal = NormalBehaviourConfiguration(42, START, timedelta(hours=1), "LOW")
    created = create_scenario_run(hospital, ScenarioConfiguration("SCN-NORMAL-001", normal), _admin())
    with pytest.raises(DigitalTwinImportError, match="completed"):
        create_case_from_simulation(created, _admin())
    completed = _run(generate=False)
    with pytest.raises(DigitalTwinImportError, match="manifest was not found"):
        create_case_from_simulation(completed, _admin())


def test_nonexistent_archived_and_unauthorized_case_fail(app):
    run = _run()
    investigator = User(username="phase8-outsider", display_name="Phase 8 Outsider", role="Investigator", is_active=True)
    investigator.set_password("Safe phase eight password 42!")
    db.session.add(investigator); db.session.commit()
    case = _case(); archived = _case("Archived"); archived.is_archived = True; db.session.commit()
    with pytest.raises(DigitalTwinImportError, match="not found"):
        attach_simulation_to_case(run, None, _admin())
    with pytest.raises(PermissionError):
        attach_simulation_to_case(run, case, investigator)
    with pytest.raises(PermissionError):
        attach_simulation_to_case(run, archived, _admin())


def test_reviewer_and_synthetic_domain_identity_cannot_import(app):
    run = _run()
    reviewer = User(username="phase8-reviewer", display_name="Phase 8 Reviewer", role="Reviewer", is_active=True)
    reviewer.set_password("Safe phase eight password 43!")
    db.session.add(reviewer); db.session.commit()
    with pytest.raises(PermissionError):
        create_case_from_simulation(run, reviewer)
    assert db.session.scalar(db.select(User).where(User.username == "USER-DOC-001")) is None


def test_atomic_failure_removes_prior_files_rows_and_new_case(app, monkeypatch):
    run = _run()
    import app.digital_twin.case_integration as integration
    real_store = integration.store_evidence_file
    calls = {"count": 0}
    def fail_second(*args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 2:
            raise RuntimeError("forced storage failure")
        return real_store(*args, **kwargs)
    monkeypatch.setattr(integration, "store_evidence_file", fail_second)
    with pytest.raises(DigitalTwinImportError, match="atomically"):
        create_case_from_simulation(run, _admin())
    assert db.session.scalar(db.select(db.func.count(Evidence.id))) == 0
    assert db.session.scalar(db.select(db.func.count(EvidenceArtifactImport.id))) == 0
    assert db.session.scalar(db.select(db.func.count(Case.id))) == 0
    files = [path for path in Path(app.config["UPLOAD_FOLDER"]).rglob("*") if path.is_file() and "generated" not in path.parts]
    assert not files


def test_result_and_derived_import_status_are_accurate(app):
    run = _run()
    case = _case()
    assert import_status(run)["status"] == "NOT_IMPORTED"
    result = attach_simulation_to_case(run, case, _admin())
    status = import_status(run, case)
    assert result["artifacts_failed"] == result["artifacts_skipped"] == 0
    assert status["status"] == "IMPORTED" and status["imported_count"] == result["artifacts_imported"]
    assert status["case_numbers"] == [case.case_number]


def test_import_audit_is_safe_and_complete(app):
    run = _run("SCN-RANSOMWARE-001")
    result = create_case_from_simulation(run, _admin())
    actions = set(db.session.scalars(db.select(SecurityAuditLog.action)).all())
    assert {"Digital Twin case creation requested", "Case created from Digital Twin simulation", "Simulation evidence attached to case"} <= actions
    logs = db.session.scalars(db.select(SecurityAuditLog).where(SecurityAuditLog.case_id == result["case_id"])).all()
    serialized = " ".join(row.details or "" for row in logs).lower()
    assert "ransomware" not in serialized and "ground_truth" not in serialized


def test_routes_show_real_controls_create_case_and_enforce_idor(app):
    run = _run()
    admin = app.test_client()
    with admin.session_transaction() as session:
        session["_user_id"] = str(_admin().id); session["_fresh"] = True
        session["session_version"] = _admin().session_version
        session["last_activity"] = datetime.now(timezone.utc).timestamp()
    # MedForensics no longer owns simulator/import routes after Meridian separation.
    page = admin.get(f"/digital-twin/sessions/{run.id}/import")
    assert page.status_code == 404
    outsider = User(username="route-outsider", display_name="Route Outsider", role="Investigator", is_active=True)
    outsider.set_password("Safe route password 42!")
    db.session.add(outsider); case = _case("Restricted"); db.session.commit()
    client = app.test_client()
    with client.session_transaction() as session:
        session["_user_id"] = str(outsider.id); session["_fresh"] = True
        session["session_version"] = outsider.session_version
        session["last_activity"] = datetime.now(timezone.utc).timestamp()
    from flask import g
    g.pop("_login_user", None)
    assert client.post(f"/digital-twin/sessions/{run.id}/import/cases/{case.id}", data={}).status_code == 404


def test_fresh_migration_creates_provenance_table(tmp_path):
    from flask_migrate import upgrade
    from app import create_app
    database = tmp_path / "phase8-migration.db"
    application = create_app({"TESTING": True, "SECRET_KEY": "migration-test",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database.as_posix()}",
        "UPLOAD_FOLDER": str(tmp_path / "uploads"), "WTF_CSRF_ENABLED": False})
    migrations = Path(__file__).resolve().parents[1] / "migrations"
    with application.app_context():
        upgrade(directory=str(migrations))
        columns = {row[1] for row in db.session.execute(db.text("PRAGMA table_info(digital_twin_artifact_imports)"))}
        sequence_columns = {row[1] for row in db.session.execute(db.text("PRAGMA table_info(mfai_sequence_runs)"))}
        membership_columns = {row[1] for row in db.session.execute(db.text("PRAGMA table_info(mfai_sequence_event_links)"))}
        revision = db.session.execute(db.text("SELECT version_num FROM alembic_version")).scalar_one()
        assert {"simulation_session_id", "case_id", "evidence_id", "artifact_id", "artifact_sha256"} <= columns
        assert {"model_hash", "context_fingerprint", "attack_chain_probability", "review_state"} <= sequence_columns
        assert {"normalized_event_id", "sequence_position", "membership_probability", "membership_state"} <= membership_columns
        assert revision == "m29a20261010"
        db.engine.dispose()
