"""Phase 3 deterministic normal hospital behaviour engine tests."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json

import pytest
from meridian_app import create_meridian_app

from app.digital_twin.foundation import hospital_foundation
from app.digital_twin.normal_behavior import (
    PROHIBITED_EVENT_KEYS, NormalBehaviourConfiguration,
    NormalBehaviourValidationError, generate_normal_activity,
    serialize_normal_events,
)
from app.extensions import db
from app.models import Claim, ForensicFinding


START = datetime(2026, 8, 1, 8, 0, tzinfo=timezone.utc)


def _config(**changes):
    base = NormalBehaviourConfiguration(seed=42, start=START, duration=timedelta(hours=8), volume="LOW")
    return replace(base, **changes)


def _events(**changes):
    return generate_normal_activity(_config(**changes))


def test_normal_generation_completes_with_real_internal_events():
    events = _events()
    assert len(events) >= 30
    assert all(row["event_id"].startswith("NORM-S42-E") for row in events)
    assert {row["category"] for row in events} >= {"Authentication", "EHR Access", "System", "Medical Device", "Network"}


def test_same_configuration_is_byte_stable_after_serialization():
    first = json.dumps(serialize_normal_events(_events()), sort_keys=True, separators=(",", ":"))
    second = json.dumps(serialize_normal_events(_events()), sort_keys=True, separators=(",", ":"))
    assert first == second


def test_different_seed_produces_permissible_variation():
    assert serialize_normal_events(_events(seed=42)) != serialize_normal_events(_events(seed=43))


def test_simulated_clock_is_ordered_varied_and_bounded():
    config = _config(duration=timedelta(minutes=30))
    events = generate_normal_activity(config)
    timestamps = [row["timestamp"] for row in events]
    assert timestamps == sorted(timestamps)
    assert len(set(timestamps)) > 5
    assert all(config.start <= value < config.start + config.duration for value in timestamps)


def test_every_event_reference_resolves_to_phase2_domain():
    data = hospital_foundation()
    ids = {row["id"] for group in ("workstations", "systems", "devices", "services") for row in data[group]}
    user_ids = {row["id"] for row in data["users"]}
    system_ids = {row["id"] for row in data["systems"]}
    network_ids = {row["id"] for row in data["networks"]}
    department_ids = {row["id"] for row in data["departments"]}
    for event in _events():
        assert event["source_id"] in ids
        assert event["actor_id"] is None or event["actor_id"] in user_ids
        assert event["target_system_id"] is None or event["target_system_id"] in system_ids
        assert event["network_id"] in network_ids
        assert event["department_id"] in department_ids


@pytest.mark.parametrize(
    ("user_id", "expected_source", "allowed_targets", "required_action"),
    (
        ("USER-DOC-001", "WS-DOC-001", {"SYS-AUTH-001", "SYS-EHR-001", "SYS-FILE-001"}, "RECORD_VIEW"),
        ("USER-NUR-001", None, {"SYS-AUTH-001", "SYS-EHR-001"}, "RECORD_VIEW"),
        ("USER-ADM-001", "WS-ADM-001", {"SYS-AUTH-001", "SYS-APP-001"}, "APPLICATION_ACCESS"),
        ("USER-IT-001", "WS-IT-001", {"SYS-AUTH-001", "SYS-BACKUP-001", "SYS-FW-001"}, "STATUS_CHECK"),
        ("USER-SOC-001", "WS-SOC-001", {"SYS-AUTH-001", "SYS-SEC-001"}, "MONITORING_REVIEW"),
    ),
)
def test_human_profiles_follow_phase2_assignments(user_id, expected_source, allowed_targets, required_action):
    user_events = [row for row in _events(user_ids=(user_id,), device_ids=("DEV-ECG-001",)) if row["actor_id"] == user_id]
    assert user_events and required_action in {row["action"] for row in user_events}
    if expected_source:
        assert {row["source_id"] for row in user_events} == {expected_source}
    assert {row["target_system_id"] for row in user_events if row["target_system_id"]} <= allowed_targets


def test_service_account_executes_only_coherent_backup_workflow():
    events = [row for row in _events(user_ids=("USER-SVC-001",), device_ids=("DEV-ECG-001",)) if row["actor_id"] == "USER-SVC-001"]
    assert [row["action"] for row in events] == [
        "SERVICE_AUTH_SUCCESS", "BACKUP_STARTED", "TRANSFER_ALLOWED", "BACKUP_COMPLETED",
    ]
    assert {row["source_id"] for row in events} == {"SVC-BACKUP-001"}
    assert {row["target_system_id"] for row in events} == {"SYS-AUTH-001", "SYS-FILE-001", "SYS-BACKUP-001"}


def test_device_activity_is_telemetry_only_and_relationship_aware():
    events = [row for row in _events(user_ids=("USER-DOC-001",), device_ids=("DEV-ECG-001",)) if row["source_type"] == "Medical Device"]
    assert {row["source_id"] for row in events} == {"DEV-ECG-001"}
    assert {row["action"] for row in events} == {"DEVICE_ONLINE", "HEARTBEAT", "TELEMETRY_ALLOWED"}
    assert {row["target_system_id"] for row in events} == {"SYS-SEC-001"}
    assert {row["network_id"] for row in events} == {"NET-MED-001"}


def test_selectors_are_honored_and_unknown_references_fail():
    selected = _events(
        department_ids=("DEPT-ADM-001",), user_ids=("USER-ADM-001",),
        system_ids=("SYS-APP-001",), device_ids=("DEV-ECG-001",),
    )
    assert selected
    assert all(row["department_id"] == "DEPT-ADM-001" for row in selected)
    assert all(row["target_system_id"] in {None, "SYS-APP-001"} for row in selected)
    with pytest.raises(NormalBehaviourValidationError, match="Unknown user_ids"):
        _events(user_ids=("USER-REAL-999",))


@pytest.mark.parametrize(
    "config",
    (
        _config(seed=-1),
        _config(start=datetime(2026, 8, 1, 8, 0)),
        _config(duration=timedelta(minutes=-1)),
        _config(duration=timedelta(days=2)),
        _config(volume="EXTREME"),
        _config(device_ids=("DEV-UNKNOWN",)),
        _config(user_ids=("USER-DOC-001", "USER-DOC-001")),
    ),
)
def test_invalid_configuration_is_rejected(config):
    with pytest.raises(NormalBehaviourValidationError):
        generate_normal_activity(config)


def test_high_volume_remains_safely_bounded():
    events = _events(volume="HIGH")
    assert 100 < len(events) <= 500


def test_no_real_patient_credentials_or_target_leakage():
    events = serialize_normal_events(_events(volume="MEDIUM"))
    encoded = json.dumps(events, sort_keys=True).lower()
    assert "password" not in encoded and "diagnosis" not in encoded and "prescription" not in encoded
    assert "patient_name" not in encoded and "mrn" not in encoded
    assert all(not PROHIBITED_EVENT_KEYS.intersection(row) for row in events)
    assert all(not PROHIBITED_EVENT_KEYS.intersection(row["metadata"]) for row in events)
    record_ids = [row["metadata"]["record_id"] for row in events if "record_id" in row["metadata"]]
    assert record_ids and all(value.startswith("PAT-SYN-") for value in record_ids)


def test_generation_has_no_forensic_finding_or_claim_side_effect(app):
    before = (
        db.session.scalar(db.select(db.func.count(ForensicFinding.id))),
        db.session.scalar(db.select(db.func.count(Claim.id))),
    )
    _events()
    after = (
        db.session.scalar(db.select(db.func.count(ForensicFinding.id))),
        db.session.scalar(db.select(db.func.count(Claim.id))),
    )
    assert after == before


def test_developer_preview_cli_is_real_deterministic_json(app):
    meridian = create_meridian_app({"TESTING": True, "SECRET_KEY": app.config["SECRET_KEY"],
        "SQLALCHEMY_DATABASE_URI": app.config["SQLALCHEMY_DATABASE_URI"],
        "UPLOAD_FOLDER": app.config["UPLOAD_FOLDER"], "WTF_CSRF_ENABLED": False})
    runner = meridian.test_cli_runner()
    args = ["preview-normal-behaviour", "--seed", "42", "--start", "2026-08-01T08:00:00+00:00", "--duration-minutes", "60", "--volume", "LOW"]
    first, second = runner.invoke(args=args), runner.invoke(args=args)
    assert first.exit_code == 0 and second.exit_code == 0
    assert first.output == second.output
    output = json.loads(first.output)
    assert output and output[0]["event_id"] == "NORM-S42-E000001"
