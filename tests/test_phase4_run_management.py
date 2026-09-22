"""Phase 4 durable normal simulation run management tests."""

from datetime import datetime, timedelta, timezone
import json

import pytest
from meridian_app import create_meridian_app

from app.digital_twin.models import SimulationSession
from app.digital_twin.normal_behavior import NormalBehaviourConfiguration
from app.digital_twin.run_management import (
    GENERATOR_VERSION, NORMAL_RUN_MODE, SimulationRunError,
    create_normal_run, execute_normal_run, reproduce_normal_run,
    run_summary, transition_normal_run,
)
from app.digital_twin.services import setup_demo_hospital
from app.extensions import db
from app.models import Claim, ForensicFinding, SecurityAuditLog, User


START = datetime(2026, 8, 1, 8, 0, tzinfo=timezone.utc)


def _admin():
    return db.session.scalar(db.select(User).where(User.username == "test-admin"))


def _config(seed=42, **changes):
    values = {
        "seed": seed, "start": START, "duration": timedelta(hours=8), "volume": "LOW",
        "department_ids": (), "user_ids": (), "system_ids": (), "device_ids": (),
    }
    values.update(changes)
    return NormalBehaviourConfiguration(**values)


def _run(app, config=None):
    hospital, _ = setup_demo_hospital(_admin())
    return create_normal_run(hospital, config or _config(), _admin())


def test_run_creation_is_durable_unique_and_synthetic(app):
    first, second = _run(app), _run(app)
    assert first.id != second.id and first.session_reference != second.session_reference
    assert first.run_mode == NORMAL_RUN_MODE and first.status == "Created"
    assert first.is_synthetic is True and first.case_id is None
    db.session.expire_all()
    assert db.session.get(SimulationSession, first.id).session_reference == first.session_reference


def test_configuration_snapshot_is_normalized_and_preserved(app):
    config = _config(
        department_ids=("DEPT-NUR-001",), user_ids=("USER-NUR-001",),
        system_ids=("SYS-EHR-001", "SYS-AUTH-001"), device_ids=("DEV-BED-001",),
    )
    run = _run(app, config)
    snapshot = json.loads(run.configuration_json)
    assert snapshot == {
        "seed": 42, "start": "2026-08-01T08:00:00+00:00", "duration_seconds": 28800,
        "volume": "LOW", "department_ids": ["DEPT-NUR-001"],
        "user_ids": ["USER-NUR-001"], "system_ids": ["SYS-AUTH-001", "SYS-EHR-001"],
        "device_ids": ["DEV-BED-001"],
    }
    assert run.random_seed == 42 and run.requested_duration_seconds == 28800


def test_created_running_complete_lifecycle_and_event_count(app):
    run = _run(app)
    events = execute_normal_run(run, _admin())
    assert run.status == "Completed" and run.started_at and run.completed_at
    assert run.generated_event_count == len(events) > 0
    assert run.event_stream_digest and len(run.event_stream_digest) == 64
    assert all(event["run_id"] == run.session_reference for event in events)


@pytest.mark.parametrize(
    ("start", "target"),
    (("Created", "Completed"), ("Created", "Failed"), ("Running", "Created"), ("Completed", "Running"), ("Failed", "Running")),
)
def test_invalid_lifecycle_transitions_fail(app, start, target):
    run = _run(app)
    run.status = start
    with pytest.raises(SimulationRunError, match="Invalid normal-run transition"):
        transition_normal_run(run, target)
    db.session.rollback()


def test_generator_and_domain_versions_and_fingerprints_are_recorded(app):
    run = _run(app)
    assert run.generator_version == GENERATOR_VERSION
    assert run.domain_version == "2.0"
    assert len(run.domain_fingerprint) == 64
    assert len(run.reproducibility_fingerprint) == 64
    summary = run_summary(run)
    assert summary["generator_version"] == GENERATOR_VERSION
    assert summary["configuration"]["seed"] == 42


def test_same_configuration_has_stable_fingerprint_and_event_digest(app):
    first, second = _run(app), _run(app)
    first_events = execute_normal_run(first, _admin())
    second_events = execute_normal_run(second, _admin())
    assert first.reproducibility_fingerprint == second.reproducibility_fingerprint
    assert first.event_stream_digest == second.event_stream_digest
    assert [{k: v for k, v in row.items() if k != "run_id"} for row in first_events] == [
        {k: v for k, v in row.items() if k != "run_id"} for row in second_events
    ]


def test_different_seed_changes_fingerprint_and_digest(app):
    first, second = _run(app, _config(42)), _run(app, _config(43))
    execute_normal_run(first, _admin())
    execute_normal_run(second, _admin())
    assert first.reproducibility_fingerprint != second.reproducibility_fingerprint
    assert first.event_stream_digest != second.event_stream_digest


def test_completed_run_reproduces_with_matching_digest(app):
    run = _run(app)
    execute_normal_run(run, _admin())
    reproduced = reproduce_normal_run(run, _admin())
    assert reproduced["matches"] is True
    assert reproduced["event_count"] == run.generated_event_count
    assert reproduced["event_stream_digest"] == run.event_stream_digest
    assert all(row["run_id"] == run.session_reference for row in reproduced["events"])


def test_failed_generation_retains_safe_metadata_and_no_partial_events(app):
    run = _run(app)

    def controlled_failure(_config, _domain):
        raise RuntimeError("secret=do-not-log-this")

    with pytest.raises(SimulationRunError, match="inspect its safe failure summary"):
        execute_normal_run(run, _admin(), generator=controlled_failure)
    db.session.refresh(run)
    assert run.status == "Failed" and run.error_count == 1
    assert run.generated_event_count == 0 and run.event_stream_digest is None
    assert run.failure_summary == "RuntimeError: normal generator execution failed"
    assert "secret" not in run.failure_summary
    assert json.loads(run.configuration_json)["seed"] == 42


def test_run_cannot_execute_twice_or_reproduce_before_completion(app):
    run = _run(app)
    with pytest.raises(SimulationRunError, match="Only completed"):
        reproduce_normal_run(run)
    execute_normal_run(run)
    with pytest.raises(SimulationRunError, match="Invalid normal-run transition"):
        execute_normal_run(run)


def test_invalid_configuration_creates_no_run_record(app):
    hospital, _ = setup_demo_hospital(_admin())
    before = db.session.scalar(db.select(db.func.count(SimulationSession.id)))
    with pytest.raises(ValueError):
        create_normal_run(hospital, _config(duration=timedelta(days=2)), _admin())
    after = db.session.scalar(db.select(db.func.count(SimulationSession.id)))
    assert after == before


def test_run_does_not_create_forensic_records_or_target_labels(app):
    before = (
        db.session.scalar(db.select(db.func.count(ForensicFinding.id))),
        db.session.scalar(db.select(db.func.count(Claim.id))),
    )
    run = _run(app)
    events = execute_normal_run(run)
    after = (
        db.session.scalar(db.select(db.func.count(ForensicFinding.id))),
        db.session.scalar(db.select(db.func.count(Claim.id))),
    )
    assert after == before and run.case_id is None and not run.telemetry
    prohibited = {"ground_truth", "attack_type", "incident_label", "expected_prediction", "target_label"}
    assert all(not prohibited.intersection(event) and not prohibited.intersection(event["metadata"]) for event in events)


def test_synthetic_users_are_not_application_accounts(app):
    run = _run(app, _config(user_ids=("USER-DOC-001",)))
    execute_normal_run(run)
    assert db.session.scalar(db.select(User).where(User.username == "USER-DOC-001")) is None
    assert run.created_by_id == _admin().id


def test_lifecycle_and_reproduction_actions_are_audited_without_payloads(app):
    run = _run(app)
    execute_normal_run(run, _admin())
    reproduce_normal_run(run, _admin())
    logs = db.session.scalars(
        db.select(SecurityAuditLog).where(SecurityAuditLog.target_reference == run.session_reference)
    ).all()
    assert {row.action for row in logs} >= {
        "Normal simulation run created", "Normal simulation run started",
        "Normal simulation run completed", "Normal simulation reproduction requested",
    }
    assert all("PAT-SYN" not in (row.details or "") for row in logs)


def test_normal_run_cli_create_show_and_reproduce(app):
    meridian = create_meridian_app({"TESTING": True, "SECRET_KEY": app.config["SECRET_KEY"],
        "SQLALCHEMY_DATABASE_URI": app.config["SQLALCHEMY_DATABASE_URI"],
        "UPLOAD_FOLDER": app.config["UPLOAD_FOLDER"], "WTF_CSRF_ENABLED": False})
    runner = meridian.test_cli_runner()
    created = runner.invoke(args=[
        "run-normal-behaviour", "--seed", "42", "--start", "2026-08-01T08:00:00+00:00",
        "--duration-minutes", "60", "--volume", "LOW",
    ])
    assert created.exit_code == 0, created.output
    summary = json.loads(created.output)
    assert summary["status"] == "Completed" and summary["event_count"] > 0
    shown = runner.invoke(args=["show-normal-run", summary["run_id"]])
    reproduced = runner.invoke(args=["reproduce-normal-run", summary["run_id"]])
    assert shown.exit_code == 0 and json.loads(shown.output)["event_stream_digest"] == summary["event_stream_digest"]
    assert reproduced.exit_code == 0 and json.loads(reproduced.output)["matches"] is True
