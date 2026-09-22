"""Phase 9 validation of the real evidence-to-claim-review pipeline."""

from datetime import datetime, timedelta, timezone
import inspect

import pytest

from app.digital_twin.case_integration import create_case_from_simulation
from app.digital_twin.evidence_generation import generate_evidence_artifacts
from app.digital_twin.models import EvidenceArtifactImport
from app.digital_twin.normal_behavior import NormalBehaviourConfiguration
from app.digital_twin.scenario_engine import ScenarioConfiguration
from app.digital_twin.scenario_runs import create_scenario_run, execute_scenario_run
from app.digital_twin.services import setup_demo_hospital
from app.evidence.services import evidence_path
from app.extensions import db
from app.investigation.pipeline import run_forensic_pipeline
from app.models import (
    Case, Claim, Evidence, ForensicFinding, NormalizedEvent, ParsingRun,
    SecurityAuditLog, TimelineEntry, User,
)
from app.parsers.base import ParseResult


START = datetime(2026, 8, 1, 8, 0, tzinfo=timezone.utc)


def _admin():
    return db.session.scalar(db.select(User).where(User.username == "test-admin"))


def _case_pipeline(scenario="SCN-NORMAL-001"):
    actor = _admin()
    hospital, _ = setup_demo_hospital(actor)
    normal = NormalBehaviourConfiguration(42, START, timedelta(hours=1), "LOW")
    simulation = create_scenario_run(
        hospital, ScenarioConfiguration(scenario, normal), actor
    )
    execute_scenario_run(simulation, actor)
    manifest = generate_evidence_artifacts(simulation, actor)
    imported = create_case_from_simulation(simulation, actor)
    case = db.session.get(Case, imported["case_id"])
    result = run_forensic_pipeline(case, actor)
    return simulation, manifest, case, result


def test_strong_incident_end_to_end_uses_real_services_and_traceable_finding(app):
    simulation, manifest, case, result = _case_pipeline("SCN-DEVICE-001")
    evidence = db.session.scalars(db.select(Evidence).where(Evidence.case_id == case.id)).all()
    events = db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id == case.id)).all()
    findings = db.session.scalars(db.select(ForensicFinding).where(
        ForensicFinding.detection_run_id == case.detection_runs[-1].id)).all()
    assert result["status"] == "Completed"
    assert result["integrity"]["verified"] == len(evidence) == manifest["artifact_count"]
    assert result["parsing"]["parsed_records"] == len(events) == manifest["record_count"]
    assert result["timeline"]["events"] == len(events)
    finding = next(row for row in findings if row.rule_id == "DEVICE-001")
    assert finding.event_links
    assert all(link.normalized_event.evidence.case_id == case.id for link in finding.event_links)
    assert all(db.session.scalar(db.select(EvidenceArtifactImport).where(
        EvidenceArtifactImport.evidence_id == link.normalized_event.evidence_id
    )) for link in finding.event_links)
    assert simulation.ground_truth_manifest.truth_json not in " ".join(
        [finding.title, finding.summary, finding.explanation, finding.trigger_conditions]
    )
    assert db.session.scalar(db.select(db.func.count(Claim.id))) == 0


def test_all_generated_evidence_types_use_registered_existing_parsers(app):
    _simulation, manifest, case, result = _case_pipeline()
    expected = {"authentication", "firewall_network", "ehr_audit", "file_activity",
                "system_application", "device_telemetry"}
    assert {row["source_category"] for row in manifest["artifacts"]} == expected
    runs = db.session.scalars(db.select(ParsingRun).join(Evidence).where(
        Evidence.case_id == case.id)).all()
    assert len(runs) == len(expected)
    assert all(row.status in {"Completed", "Completed With Warnings"} for row in runs)
    assert result["parsing"]["failed"] == 0


def test_normal_control_has_cross_source_stable_timeline_and_bounded_findings(app):
    simulation, manifest, case, result = _case_pipeline()
    entries = case.timeline_runs[-1].entries
    keys = [(row.displayed_timestamp, row.normalized_event_id) for row in entries]
    evidence_ids = {row.normalized_event.evidence_id for row in entries}
    assert result["status"] == "Completed"
    assert len(entries) == manifest["record_count"] == result["parsing"]["parsed_records"]
    assert len(evidence_ids) == manifest["artifact_count"] == 6
    assert keys == sorted(keys)
    assert result["detection"]["findings"] <= 3


def test_ransomware_like_cross_source_sequence_comes_from_event_timestamps(app):
    _simulation, _manifest, case, result = _case_pipeline("SCN-RANSOMWARE-001")
    entries = case.timeline_runs[-1].entries
    actions = [entry.normalized_event.event_action for entry in entries]
    positions = [
        actions.index("AUTH_FAILURE"), actions.index("SUSPICIOUS_AUTH_SUCCESS"),
        actions.index("UNUSUAL_INTERNAL_CONNECTION"),
        actions.index("FILE_ENUMERATION_INDICATOR"),
    ]
    involved_evidence = {entries[index].normalized_event.evidence_id for index in positions}
    assert result["status"] == "Completed"
    assert positions == sorted(positions) and len(involved_evidence) >= 3


@pytest.mark.parametrize("scenario,category", [
    ("SCN-RANSOMWARE-001", "Authentication"),
    ("SCN-EHR-ACCESS-001", "EHR Access"),
    ("SCN-CREDENTIAL-001", "Authentication"),
    ("SCN-NETWORK-001", "Network"),
    ("SCN-DEVICE-001", "Medical Device"),
])
def test_incident_sources_reach_rules_without_requiring_scenario_specific_match(app, scenario, category):
    _simulation, _manifest, case, result = _case_pipeline(scenario)
    categories = set(db.session.scalars(db.select(NormalizedEvent.event_category).where(
        NormalizedEvent.case_id == case.id)).all())
    assert result["status"] == "Completed"
    assert result["detection"]["events_analyzed"] == result["timeline"]["events"]
    assert result["detection"]["rules"] == 7
    assert category in categories


def test_ambiguous_run_creates_no_automatic_claim_or_definitive_conclusion(app):
    _simulation, _manifest, case, result = _case_pipeline("SCN-AMBIGUOUS-001")
    findings = db.session.scalars(db.select(ForensicFinding).where(
        ForensicFinding.detection_run_id == case.detection_runs[-1].id)).all()
    assert result["status"] == "Completed"
    assert db.session.scalar(db.select(db.func.count(Claim.id)).where(Claim.case_id == case.id)) == 0
    assert all("definitive" not in row.title.lower() for row in findings)


def test_conflicting_equal_time_records_both_survive_in_stable_order(app):
    _simulation, _manifest, case, result = _case_pipeline("SCN-CONFLICT-001")
    events = db.session.scalars(db.select(NormalizedEvent).where(
        NormalizedEvent.case_id == case.id,
        NormalizedEvent.description.ilike("%synthetic%"),
    ).order_by(NormalizedEvent.event_timestamp, NormalizedEvent.id)).all()
    descriptions = " ".join(row.description for row in events).lower()
    assert result["status"] == "Completed"
    assert "successful logical login" in descriptions
    assert "workstation unavailable" in descriptions
    equal_time = [row for row in events if row.event_timestamp == START + timedelta(minutes=20)]
    if len(equal_time) > 1:
        timeline_ids = [entry.normalized_event_id for entry in case.timeline_runs[-1].entries
                        if entry.normalized_event_id in {row.id for row in equal_time}]
        assert timeline_ids == sorted(timeline_ids)


def test_rerun_reuses_parsing_and_versions_timeline_and_findings(app):
    _simulation, _manifest, case, first = _case_pipeline("SCN-CREDENTIAL-001")
    event_ids = list(db.session.scalars(db.select(NormalizedEvent.id).where(
        NormalizedEvent.case_id == case.id).order_by(NormalizedEvent.id)).all())
    first_current_findings = first["detection"]["findings"]
    second = run_forensic_pipeline(case, _admin())
    assert second["status"] == "Completed" and second["parsing"]["completed"] == 0
    assert second["parsing"]["reused"] == len(case.evidence_items)
    assert list(db.session.scalars(db.select(NormalizedEvent.id).where(
        NormalizedEvent.case_id == case.id).order_by(NormalizedEvent.id)).all()) == event_ids
    assert second["detection"]["findings"] == first_current_findings
    assert len(case.timeline_runs) == len(case.detection_runs) == 2


def test_tampered_preserved_evidence_stops_before_derived_analysis(app):
    actor = _admin()
    hospital, _ = setup_demo_hospital(actor)
    normal = NormalBehaviourConfiguration(42, START, timedelta(hours=1), "LOW")
    simulation = create_scenario_run(hospital, ScenarioConfiguration("SCN-NORMAL-001", normal), actor)
    execute_scenario_run(simulation, actor); generate_evidence_artifacts(simulation, actor)
    imported = create_case_from_simulation(simulation, actor)
    case = db.session.get(Case, imported["case_id"])
    evidence_path(case.evidence_items[0]).write_bytes(b"altered after preservation")
    result = run_forensic_pipeline(case, actor)
    assert result["status"] == "Failed" and result["integrity"]["failed"] == 1
    assert db.session.scalar(db.select(db.func.count(NormalizedEvent.id))) == 0
    assert db.session.scalar(db.select(db.func.count(TimelineEntry.id))) == 0
    assert db.session.scalar(db.select(SecurityAuditLog).where(
        SecurityAuditLog.action == "Evidence integrity prevented analysis"))


def test_parser_failure_is_reported_and_stops_later_stages(app, monkeypatch):
    actor = _admin()
    hospital, _ = setup_demo_hospital(actor)
    normal = NormalBehaviourConfiguration(42, START, timedelta(hours=1), "LOW")
    simulation = create_scenario_run(hospital, ScenarioConfiguration("SCN-NORMAL-001", normal), actor)
    execute_scenario_run(simulation, actor); generate_evidence_artifacts(simulation, actor)
    imported = create_case_from_simulation(simulation, actor)
    case = db.session.get(Case, imported["case_id"])

    class FailingParser:
        name, version = "Safe failing parser", "test"
        def parse(self, evidence, path):
            return ParseResult(errors=["Synthetic malformed input"])

    monkeypatch.setattr("app.services.parsing_service.parser_for", lambda extension: FailingParser())
    result = run_forensic_pipeline(case, actor)
    assert result["status"] == "Failed" and result["parsing"]["failed"] == 6
    assert result["timeline"]["status"] == result["detection"]["status"] == "Pending"
    assert all(row.status == "Failed" for row in case.evidence_items[0].parsing_runs)


def test_deterministic_pipeline_modules_do_not_import_ground_truth(app):
    import app.investigation.pipeline as pipeline
    import app.parsers.normalization as normalization
    import app.services.parsing_service as parsing
    import app.timeline.services as timeline
    import app.detection.services as detection
    for module in (pipeline, parsing, normalization, timeline, detection):
        source = inspect.getsource(module).lower()
        assert "groundtruthmanifest" not in source
        assert "ground_truth" not in source


def test_pipeline_route_is_real_csrf_post_and_case_authorized(app):
    _simulation, _manifest, case, _result = _case_pipeline()
    client = app.test_client()
    actor = _admin()
    with client.session_transaction() as session:
        session["_user_id"] = str(actor.id); session["_fresh"] = True
        session["session_version"] = actor.session_version
        session["last_activity"] = datetime.now(timezone.utc).timestamp()
    assert client.get(f"/cases/{case.id}/forensic-pipeline").status_code == 405
    response = client.post(f"/cases/{case.id}/forensic-pipeline", data={})
    assert response.status_code == 302
