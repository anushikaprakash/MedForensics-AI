"""Phase 5 safe composed scenario engine and library tests."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import socket
import subprocess

import pytest
from meridian_app import create_meridian_app

from app.digital_twin.foundation import hospital_foundation
from app.digital_twin.normal_behavior import NormalBehaviourConfiguration, generate_normal_activity
from app.digital_twin.run_management import SimulationRunError
from app.digital_twin.scenario_engine import (
    SCENARIO_ENGINE_VERSION, ScenarioConfiguration, ScenarioValidationError,
    generate_scenario_activity, prepare_scenario,
)
from app.digital_twin.scenario_library import (
    SCENARIO_LIBRARY, ScenarioDefinitionError, scenario_definition,
)
from app.digital_twin.scenario_runs import (
    SCENARIO_RUN_MODE, create_scenario_run, execute_scenario_run,
    reproduce_scenario_run,
)
from app.digital_twin.services import setup_demo_hospital
from app.extensions import db
from app.models import User


START = datetime(2026, 8, 1, 8, 0, tzinfo=timezone.utc)
EXPECTED = {
    "SCN-NORMAL-001", "SCN-RANSOMWARE-001", "SCN-EHR-ACCESS-001",
    "SCN-CREDENTIAL-001", "SCN-INSIDER-001", "SCN-NETWORK-001",
    "SCN-DEVICE-001", "SCN-EXFILTRATION-001", "SCN-AMBIGUOUS-001",
    "SCN-CONFLICT-001",
}
PROHIBITED = {
    "scenario_id", "scenario_name", "attack_type", "ground_truth", "expected_label",
    "expected_prediction", "malicious", "is_attack", "target_label",
}


def _normal(seed=42, **changes):
    values = {"seed": seed, "start": START, "duration": timedelta(hours=1), "volume": "LOW"}
    values.update(changes)
    return NormalBehaviourConfiguration(**values)


def _config(scenario_id, seed=42, **changes):
    normal = changes.pop("normal", _normal(seed))
    return ScenarioConfiguration(scenario_id=scenario_id, normal=normal, **changes)


def _output(scenario_id, **changes):
    return generate_scenario_activity(_config(scenario_id, **changes))


def _actions(output):
    return [row["action"] for row in output.events]


def _admin():
    return db.session.scalar(db.select(User).where(User.username == "test-admin"))


def test_registry_ids_are_unique_complete_versioned_and_synthetic():
    assert set(SCENARIO_LIBRARY) == EXPECTED
    assert len(SCENARIO_LIBRARY) == len(set(SCENARIO_LIBRARY))
    assert all(row.version == "1.0" and row.enabled and row.synthetic_only for row in SCENARIO_LIBRARY.values())


def test_unknown_and_disabled_scenarios_fail(monkeypatch):
    with pytest.raises(ScenarioDefinitionError, match="registered"):
        scenario_definition("SCN-UNKNOWN")
    disabled = replace(SCENARIO_LIBRARY["SCN-NORMAL-001"], enabled=False)
    monkeypatch.setitem(SCENARIO_LIBRARY, disabled.scenario_id, disabled)
    with pytest.raises(ScenarioDefinitionError, match="disabled"):
        scenario_definition(disabled.scenario_id)


def test_normal_control_is_phase3_baseline_without_incident_actions():
    normal = _normal()
    baseline = generate_normal_activity(normal)
    output = generate_scenario_activity(ScenarioConfiguration("SCN-NORMAL-001", normal))
    assert len(output.events) == len(baseline)
    assert [row["action"] for row in output.events] == [row["action"] for row in baseline]
    assert not any("INDICATOR" in row["action"] or row["action"] == "AUTH_FAILURE" for row in output.events)


def test_ransomware_like_sequence_has_safe_meaningful_stages(tmp_path):
    sentinel = tmp_path / "must-not-change.txt"
    sentinel.write_text("unchanged", encoding="utf-8")
    output = _output("SCN-RANSOMWARE-001")
    actions = _actions(output)
    assert actions.count("AUTH_FAILURE") >= 2
    assert {"SUSPICIOUS_AUTH_SUCCESS", "UNUSUAL_INTERNAL_CONNECTION", "FILE_ENUMERATION_INDICATOR", "FILE_MODIFICATION_INDICATOR", "SECURITY_SERVICE_STATE_INDICATOR", "AVAILABILITY_DEGRADATION_INDICATOR"} <= set(actions)
    assert actions.index("SUSPICIOUS_AUTH_SUCCESS") < actions.index("FILE_MODIFICATION_INDICATOR") < actions.index("AVAILABILITY_DEGRADATION_INDICATOR")
    assert sentinel.read_text(encoding="utf-8") == "unchanged"


def test_unauthorized_ehr_uses_valid_resource_and_synthetic_records():
    output = _output("SCN-EHR-ACCESS-001")
    reads = [row for row in output.events if row["action"] == "EHR_BULK_READ"]
    assert len(reads) >= 4 and {row["target_system_id"] for row in reads} == {"SYS-EHR-001"}
    assert all(row["metadata"]["record_id"].startswith("PAT-SYN-") for row in reads)
    assert "ACCESS_WINDOW_ANOMALY" in _actions(output)


def test_credential_compromise_sequence_uses_valid_identity_and_workstation():
    output = _output("SCN-CREDENTIAL-001")
    actions = _actions(output)
    assert actions.index("AUTH_FAILURE") < actions.index("SUSPICIOUS_AUTH_SUCCESS") < actions.index("OUT_OF_PROFILE_ACCESS")
    data = hospital_foundation()
    users = {row["id"] for row in data["users"]}
    workstations = {row["id"] for row in data["workstations"]}
    unusual = next(row for row in output.events if row["action"] == "WORKSTATION_CONTEXT_MISMATCH")
    assert unusual["actor_id"] in users and unusual["source_id"] in workstations


def test_insider_misuse_uses_valid_identity_without_guilt_conclusion():
    output = _output("SCN-INSIDER-001")
    assert {"VALID_AUTHENTICATION", "NORMAL_RESOURCE_ACCESS", "HIGH_VOLUME_ACCESS", "CROSS_DEPARTMENT_ACCESS"} <= set(_actions(output))
    text = " ".join(row["message"] for row in output.events).lower()
    assert "guilty" not in text and "criminal" not in text and "intent is not inferred" in text


def test_network_intrusion_is_synthetic_indicators_only():
    output = _output("SCN-NETWORK-001")
    assert {"CONNECTION_ATTEMPT_INDICATOR", "CONNECTION_BLOCKED", "CONNECTION_ALLOWED_AFTER_FAILURES", "UNEXPECTED_SEGMENT_ACCESS"} <= set(_actions(output))
    assert all(row["category"] in {"Network", "System", "Authentication", "EHR Access", "File Activity", "Security", "Medical Device"} for row in output.events)


def test_device_tampering_targets_only_real_synthetic_device():
    output = _output("SCN-DEVICE-001", target_device_id="DEV-PUMP-001")
    relevant = [row for row in output.events if row["action"] in {"MANAGEMENT_ACCESS_INDICATOR", "CONFIG_CHANGE_INDICATOR", "CHECKSUM_MISMATCH_INDICATOR", "DEVICE_RECONNECT", "DEVICE_SECURITY_ALERT"}]
    assert relevant and {row["source_id"] for row in relevant} == {"DEV-PUMP-001"}
    assert all(row["source_type"] == "Medical Device" for row in relevant)
    assert "no command or setting was applied" in " ".join(row["message"] for row in relevant)


def test_exfiltration_like_has_no_real_transfer_or_archive():
    output = _output("SCN-EXFILTRATION-001")
    assert {"HIGH_VOLUME_FILE_READ", "ARCHIVE_CREATION_INDICATOR", "OUTBOUND_TRANSFER_INDICATOR", "FIREWALL_ALERT"} <= set(_actions(output))
    messages = " ".join(row["message"] for row in output.events)
    assert "no archive was created" in messages and "no data was transmitted" in messages


def test_ambiguous_scenario_is_sparse_incomplete_and_non_definitive():
    output = _output("SCN-AMBIGUOUS-001")
    injected = [row for row in output.events if row["action"] in {"AUTH_FAILURE", "AUTH_SUCCESS", "MILD_CONTEXT_ANOMALY", "TELEMETRY_GAP"}]
    assert len(injected) == 4 and injected[-1]["result"] == "INCOMPLETE"
    assert "insufficient for a definitive conclusion" in " ".join(row["message"] for row in injected)


def test_conflicting_evidence_preserves_both_unresolved_sources():
    output = _output("SCN-CONFLICT-001")
    login = next(row for row in output.events if row["action"] == "AUTH_LOGIN_SUCCESS")
    offline = next(row for row in output.events if row["action"] == "WORKSTATION_OFFLINE_INDICATOR")
    allowed = next(row for row in output.events if row["action"] == "FIREWALL_SESSION_ALLOWED")
    absent = next(row for row in output.events if row["action"] == "APPLICATION_ACTIVITY_ABSENT")
    assert login["timestamp"] == offline["timestamp"]
    assert allowed["timestamp"] == absent["timestamp"]
    assert offline["result"] == "CONFLICTING" and absent["result"] == "INCOMPLETE"


@pytest.mark.parametrize("scenario_id", sorted(EXPECTED))
def test_every_scenario_is_deterministic_ordered_bounded_and_leak_free(scenario_id):
    first, second = _output(scenario_id), _output(scenario_id)
    assert first.events == second.events and first.control_metadata == second.control_metadata
    assert [row["timestamp"] for row in first.events] == sorted(row["timestamp"] for row in first.events)
    assert 0 < len(first.events) <= 600
    assert all(not PROHIBITED.intersection(row) and not PROHIBITED.intersection(row["metadata"]) for row in first.events)
    assert first.control_metadata["scenario_id"] == scenario_id


def test_different_seed_changes_scenario_output():
    assert _output("SCN-RANSOMWARE-001", seed=42).events != _output("SCN-RANSOMWARE-001", seed=43).events


def test_incident_occurs_after_normal_activity_and_inside_window():
    output = _output("SCN-RANSOMWARE-001", incident_offset_seconds=1200)
    anomaly = next(row for row in output.events if row["action"] == "AUTH_FAILURE")
    assert anomaly["timestamp"] == START + timedelta(seconds=1200)
    assert any(row["timestamp"] < anomaly["timestamp"] for row in output.events)
    assert all(START <= row["timestamp"] < START + timedelta(hours=1) for row in output.events)


@pytest.mark.parametrize(
    "config",
    (
        _config("SCN-RANSOMWARE-001", intensity="EXTREME"),
        _config("SCN-RANSOMWARE-001", incident_offset_seconds=3599),
        _config("SCN-EHR-ACCESS-001", target_system_id="SYS-FILE-001"),
        _config("SCN-DEVICE-001", target_system_id="SYS-EHR-001"),
        _config("SCN-RANSOMWARE-001", target_device_id="DEV-PUMP-001"),
        _config("SCN-CREDENTIAL-001", target_user_id="USER-SVC-001"),
    ),
)
def test_invalid_parameters_and_target_types_fail(config):
    with pytest.raises((ScenarioValidationError, ScenarioDefinitionError)):
        prepare_scenario(config)


def test_safety_guard_proves_no_socket_or_subprocess_is_used(monkeypatch):
    def forbidden(*_args, **_kwargs):
        raise AssertionError("external operation attempted")
    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    assert _output("SCN-NETWORK-001").events
    assert _output("SCN-RANSOMWARE-001").events


def test_scenario_run_completes_associates_events_and_reproduces(app):
    hospital, _ = setup_demo_hospital(_admin())
    run = create_scenario_run(hospital, _config("SCN-RANSOMWARE-001"), _admin())
    events = execute_scenario_run(run, _admin())
    assert run.status == "Completed" and run.run_mode == SCENARIO_RUN_MODE
    assert run.scenario_code == "SCN-RANSOMWARE-001" and run.generator_version == SCENARIO_ENGINE_VERSION
    assert run.generated_event_count == len(events) and all(row["run_id"] == run.session_reference for row in events)
    reproduced = reproduce_scenario_run(run, _admin())
    assert reproduced["matches"] and reproduced["event_stream_digest"] == run.event_stream_digest
    assert json.loads(run.configuration_json)["scenario_parameters"]["scenario_id"] == "SCN-RANSOMWARE-001"


def test_scenario_failure_uses_phase4_failed_lifecycle(app):
    hospital, _ = setup_demo_hospital(_admin())
    run = create_scenario_run(hospital, _config("SCN-NETWORK-001"), _admin())
    def fail(_config, _domain):
        raise RuntimeError("secret scenario detail")
    with pytest.raises(SimulationRunError):
        execute_scenario_run(run, _admin(), generator=fail)
    db.session.refresh(run)
    assert run.status == "Failed" and run.failure_summary == "RuntimeError: scenario generator execution failed"
    assert run.generated_event_count == 0 and run.event_stream_digest is None


def test_cli_lists_runs_and_reproduces_real_scenarios(app):
    meridian = create_meridian_app({"TESTING": True, "SECRET_KEY": app.config["SECRET_KEY"],
        "SQLALCHEMY_DATABASE_URI": app.config["SQLALCHEMY_DATABASE_URI"],
        "UPLOAD_FOLDER": app.config["UPLOAD_FOLDER"], "WTF_CSRF_ENABLED": False})
    runner = meridian.test_cli_runner()
    listed = runner.invoke(args=["list-scenarios"])
    assert listed.exit_code == 0 and {row["scenario_id"] for row in json.loads(listed.output)} == EXPECTED
    created = runner.invoke(args=["run-scenario", "--scenario", "SCN-AMBIGUOUS-001", "--seed", "42"])
    assert created.exit_code == 0, created.output
    summary = json.loads(created.output)
    assert summary["status"] == "Completed"
    reproduced = runner.invoke(args=["reproduce-scenario-run", summary["run_id"]])
    assert reproduced.exit_code == 0 and json.loads(reproduced.output)["matches"] is True
