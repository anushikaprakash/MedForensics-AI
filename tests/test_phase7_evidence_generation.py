"""Phase 7 deterministic evidence artifact generation and parser round trips."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
import csv
import hashlib
import io
import json
import socket
import subprocess

import pytest

from app.digital_twin.evidence_generation import (
    ARTIFACT_SPECS, EvidenceGenerationError, generate_evidence_artifacts,
    load_artifact_manifest, run_artifact_directory, verify_evidence_artifacts,
)
from app.digital_twin.ground_truth import assert_evidence_events_are_truth_free
from app.digital_twin.normal_behavior import NormalBehaviourConfiguration
from app.digital_twin.scenario_engine import ScenarioConfiguration
from app.digital_twin.scenario_runs import create_scenario_run, execute_scenario_run
from app.digital_twin.services import setup_demo_hospital
from app.extensions import db
from app.models import SecurityAuditLog, User
from app.parsers import parser_for


START = datetime(2026, 8, 1, 8, 0, tzinfo=timezone.utc)


def _admin():
    return db.session.scalar(db.select(User).where(User.username == "test-admin"))


def _completed(scenario="SCN-NORMAL-001", seed=42):
    hospital, _ = setup_demo_hospital(_admin())
    normal = NormalBehaviourConfiguration(seed, START, timedelta(hours=1), "LOW")
    run = create_scenario_run(hospital, ScenarioConfiguration(scenario, normal), _admin())
    events = execute_scenario_run(run, _admin())
    return run, events


def _artifact_paths(run):
    manifest = load_artifact_manifest(run.session_reference)
    directory = run_artifact_directory(run.session_reference)
    return manifest, {row["source_category"]: directory / row["filename"] for row in manifest["artifacts"]}


def _parse(path):
    return parser_for(path.suffix).parse(SimpleNamespace(source_system="Meridian Synthetic Source"), path)


def test_normal_and_incident_runs_generate_complete_artifact_sets(app):
    normal, normal_events = _completed()
    normal_manifest = generate_evidence_artifacts(normal, _admin())
    assert normal_manifest["status"] == "COMPLETE"
    assert normal_manifest["record_count"] == len(normal_events)
    assert normal_manifest["artifact_count"] >= 5
    incident, incident_events = _completed("SCN-RANSOMWARE-001")
    incident_manifest = generate_evidence_artifacts(incident, _admin())
    assert incident_manifest["record_count"] == len(incident_events)
    assert {"authentication", "firewall_network", "file_activity", "system_application"} <= {
        row["source_category"] for row in incident_manifest["artifacts"]
    }


def test_json_csv_and_log_outputs_are_valid_and_counts_match(app):
    run, events = _completed()
    manifest = generate_evidence_artifacts(run)
    directory = run_artifact_directory(run.session_reference)
    count = 0
    for item in manifest["artifacts"]:
        path = directory / item["filename"]
        if path.suffix == ".json":
            records = json.loads(path.read_text(encoding="utf-8"))["events"]
        elif path.suffix == ".csv":
            with path.open(encoding="utf-8", newline="") as handle:
                records = list(csv.DictReader(handle))
        else:
            records = path.read_text(encoding="utf-8").splitlines()
        assert len(records) == item["record_count"]
        count += len(records)
    assert count == len(events)


@pytest.mark.parametrize("source_category", sorted(ARTIFACT_SPECS))
def test_every_generated_source_type_round_trips_through_existing_parser(app, source_category):
    run, _ = _completed()
    generate_evidence_artifacts(run)
    manifest, paths = _artifact_paths(run)
    if source_category not in paths:
        pytest.skip(f"Normal control has no {source_category} records")
    descriptor = next(row for row in manifest["artifacts"] if row["source_category"] == source_category)
    result = _parse(paths[source_category])
    assert result.parsed_records == descriptor["record_count"] > 0
    assert result.skipped_records == 0
    assert all(row["event_timestamp"] is not None and row["source_system"] for row in result.events)


def test_strong_scenario_to_artifacts_to_parser_round_trip(app):
    run, events = _completed("SCN-RANSOMWARE-001")
    manifest = generate_evidence_artifacts(run)
    _, paths = _artifact_paths(run)
    authentication = _parse(paths["authentication"])
    network = _parse(paths["firewall_network"])
    files = _parse(paths["file_activity"])
    assert authentication.parsed_records and network.parsed_records and files.parsed_records
    parsed_actions = {row["event_action"] for result in (authentication, network, files) for row in result.events}
    original_actions = {row["action"] for row in events}
    assert {"AUTH_FAILURE", "UNUSUAL_INTERNAL_CONNECTION", "FILE_MODIFICATION_INDICATOR"} <= parsed_actions <= original_actions
    assert sum(row["record_count"] for row in manifest["artifacts"]) == len(events)


def test_same_run_regeneration_is_byte_identical_and_only_verifies(app):
    run, _ = _completed()
    first = generate_evidence_artifacts(run)
    directory = run_artifact_directory(run.session_reference)
    before = {path.name: path.read_bytes() for path in directory.iterdir()}
    second = generate_evidence_artifacts(run)
    after = {path.name: path.read_bytes() for path in directory.iterdir()}
    assert first == second and before == after
    assert [row["filename"] for row in first["artifacts"]] == [row["filename"] for row in second["artifacts"]]


def test_content_hashes_match_bytes_and_detect_changed_content(app):
    run, _ = _completed()
    manifest = generate_evidence_artifacts(run)
    directory = run_artifact_directory(run.session_reference)
    for item in manifest["artifacts"]:
        content = (directory / item["filename"]).read_bytes()
        assert hashlib.sha256(content).hexdigest() == item["content_sha256"]
        assert hashlib.sha256(content + b"changed").hexdigest() != item["content_sha256"]
    assert verify_evidence_artifacts(run.session_reference)["verified"] is True


def test_finalized_artifact_mutation_is_detected_and_not_overwritten(app):
    run, _ = _completed()
    manifest = generate_evidence_artifacts(run)
    path = run_artifact_directory(run.session_reference) / manifest["artifacts"][0]["filename"]
    path.write_bytes(path.read_bytes() + b"tampered")
    assert verify_evidence_artifacts(run.session_reference)["verified"] is False
    with pytest.raises(EvidenceGenerationError, match="silent overwrite"):
        generate_evidence_artifacts(run)


def test_artifacts_and_manifest_do_not_leak_ground_truth(app):
    run, events = _completed("SCN-RANSOMWARE-001")
    manifest = generate_evidence_artifacts(run)
    assert_evidence_events_are_truth_free(events)
    assert_evidence_events_are_truth_free([manifest])
    directory = run_artifact_directory(run.session_reference)
    forbidden_values = (run.scenario_code.lower(), "ransomware-like", "ground_truth", "expected_label", "is_malicious")
    for item in manifest["artifacts"]:
        assert run.scenario_code.lower() not in item["filename"].lower()
        text = (directory / item["filename"]).read_text(encoding="utf-8").lower()
        assert not any(value in text for value in forbidden_values)
    manifest_text = (directory / "artifact_manifest.json").read_text(encoding="utf-8").lower()
    assert not any(value in manifest_text for value in forbidden_values)


def test_synthetic_ids_private_addresses_and_paths_only(app):
    run, _ = _completed("SCN-EHR-ACCESS-001")
    generate_evidence_artifacts(run)
    _, paths = _artifact_paths(run)
    ehr = paths["ehr_audit"].read_text(encoding="utf-8")
    assert "PAT-SYN-" in ehr and "patient_name" not in ehr.lower()
    for path in paths.values():
        content = path.read_text(encoding="utf-8")
        assert "C:\\Users\\" not in content and "/home/" not in content


def test_conflicting_cross_source_records_survive_serialization(app):
    run, _ = _completed("SCN-CONFLICT-001")
    generate_evidence_artifacts(run)
    _, paths = _artifact_paths(run)
    auth_actions = {row["event_action"] for row in _parse(paths["authentication"]).events}
    system_actions = {row["event_action"] for row in _parse(paths["system_application"]).events}
    network_actions = {row["event_action"] for row in _parse(paths["firewall_network"]).events}
    assert "AUTH_LOGIN_SUCCESS" in auth_actions and "WORKSTATION_OFFLINE_INDICATOR" in system_actions
    assert "FIREWALL_SESSION_ALLOWED" in network_actions and "APPLICATION_ACTIVITY_ABSENT" in system_actions


def test_ambiguous_collection_gap_is_preserved(app):
    run, _ = _completed("SCN-AMBIGUOUS-001")
    generate_evidence_artifacts(run)
    _, paths = _artifact_paths(run)
    system = _parse(paths["system_application"])
    gap = next(row for row in system.events if row["event_action"] == "TELEMETRY_GAP")
    assert "limits interpretation" in gap["description"]


def test_invalid_run_path_incomplete_run_and_unsupported_mode_fail(app):
    with pytest.raises(EvidenceGenerationError, match="Invalid simulation run reference"):
        run_artifact_directory("../escape")
    hospital, _ = setup_demo_hospital(_admin())
    normal = NormalBehaviourConfiguration(42, START, timedelta(hours=1), "LOW")
    created = create_scenario_run(hospital, ScenarioConfiguration("SCN-NORMAL-001", normal), _admin())
    with pytest.raises(EvidenceGenerationError, match="completed"):
        generate_evidence_artifacts(created)
    created.status = "Completed"; created.run_mode = "Unsupported"
    with pytest.raises(EvidenceGenerationError, match="does not support"):
        generate_evidence_artifacts(created)


def test_no_network_subprocess_or_uncontrolled_host_file_changes(app, tmp_path, monkeypatch):
    sentinel = tmp_path / "outside-artifact-root.txt"
    sentinel.write_text("unchanged", encoding="utf-8")
    monkeypatch.setattr(socket, "socket", lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("network used")))
    monkeypatch.setattr(subprocess, "Popen", lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("subprocess used")))
    run, _ = _completed("SCN-NETWORK-001")
    generate_evidence_artifacts(run)
    assert sentinel.read_text(encoding="utf-8") == "unchanged"
    assert run_artifact_directory(run.session_reference).is_relative_to(Path(app.config["UPLOAD_FOLDER"]).resolve())


def test_audit_records_actions_without_evidence_content(app):
    run, _ = _completed()
    manifest = generate_evidence_artifacts(run, _admin())
    verify_evidence_artifacts(run.session_reference, _admin())
    logs = db.session.scalars(db.select(SecurityAuditLog).where(SecurityAuditLog.target_reference == run.session_reference)).all()
    actions = {row.action for row in logs}
    assert {"Synthetic evidence generation requested", "Synthetic evidence artifact generated", "Synthetic evidence artifact digest verified"} <= actions
    details = " ".join(row.details or "" for row in logs)
    assert "description" not in details and "PAT-SYN" not in details


def test_meridian_cli_is_not_registered_on_medforensics(app):
    commands = app.cli.list_commands(None)
    assert "generate-synthetic-evidence" not in commands
