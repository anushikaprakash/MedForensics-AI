"""Pass C: real Meridian ZIPs cross an offline boundary into the real pipeline."""

from __future__ import annotations

from io import BytesIO
import builtins
import hashlib
import importlib.abc
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import pytest

from app.cases.services import create_case
from app.evidence.meridian_import import MeridianImportError, import_package_to_case, validate_package
from app.extensions import db
from app.investigation.pipeline import run_forensic_pipeline
from app.interoperability.meridian_package import MANIFEST_NAME, PROHIBITED_KEYS
from app.models import (Evidence, EvidenceAuditLog, ForensicFinding,
                        MeridianPackageArtifactImport, MeridianPackageImport,
                        NormalizedEvent, ParsingRun, TimelineEntry, User)


SCENARIOS = (("normal", "SCN-NORMAL-001"), ("incident", "SCN-RANSOMWARE-001"))


class _DenyMeridianRuntime(importlib.abc.MetaPathFinder):
    blocked = ("meridian_app", "app.digital_twin.services", "app.digital_twin.scenario_",
               "app.digital_twin.run_management", "app.digital_twin.ground_truth")

    def find_spec(self, fullname, path=None, target=None):
        if fullname.startswith(self.blocked):
            raise AssertionError(f"MedForensics attempted to initialize Meridian runtime: {fullname}")
        return None


def _generate(tmp_path: Path, label: str, scenario: str):
    package = tmp_path / f"{label}.zip"
    evaluation = tmp_path / f"{label}-evaluation.json"
    command = [sys.executable, "-m", "tools.pass_c_generate_meridian",
               "--scenario", scenario, "--package", str(package),
               "--evaluation", str(evaluation), "--database", str(tmp_path / "meridian.db"),
               "--storage", str(tmp_path / "meridian-storage")]
    subprocess.run(command, cwd=Path(__file__).parents[1], check=True, capture_output=True, text=True)
    return package, evaluation


def _consume_offline(package_path: Path, label: str):
    """Consumer boundary: accepts package bytes and MedForensics state only."""
    guard = _DenyMeridianRuntime()
    original_import = builtins.__import__

    def deny_runtime_import(name, *args, **kwargs):
        if name.startswith(guard.blocked):
            raise AssertionError(f"MedForensics attempted to import Meridian runtime: {name}")
        return original_import(name, *args, **kwargs)

    module_snapshot = {name: id(module) for name, module in sys.modules.items()
                       if name.startswith(guard.blocked)}
    sys.meta_path.insert(0, guard)
    builtins.__import__ = deny_runtime_import
    try:
        actor = db.session.scalar(db.select(User).where(User.username == "test-admin"))
        case = create_case(title=f"Pass C {label}", hospital_name="Meridian Care Hospital",
                           incident_type="Other", description="Offline portable evidence validation",
                           status="Open", priority="Medium", investigator_name=actor.display_name)
        db.session.commit()
        raw = package_path.read_bytes()
        validated = validate_package(BytesIO(raw))
        imported = import_package_to_case(validated, case, actor)
        pipeline = run_forensic_pipeline(case, actor)
        return case, raw, validated["manifest"], imported, pipeline
    finally:
        builtins.__import__ = original_import
        sys.meta_path.remove(guard)
        assert module_snapshot == {name: id(module) for name, module in sys.modules.items()
                                   if name.startswith(guard.blocked)}


def _database_text(case_id: int) -> str:
    values = []
    package = db.session.scalar(db.select(MeridianPackageImport).where(MeridianPackageImport.case_id == case_id))
    for row in [package, *package.artifacts]:
        for column in row.__table__.columns:
            values.append(str(getattr(row, column.name, "") or ""))
    for model in (Evidence, NormalizedEvent, ForensicFinding):
        rows = db.session.scalars(db.select(model).where(model.case_id == case_id)).all()
        for row in rows:
            for column in row.__table__.columns:
                values.append(str(getattr(row, column.name, "") or ""))
    derived = db.session.scalars(db.select(TimelineEntry).join(NormalizedEvent).where(
        NormalizedEvent.case_id == case_id)).all()
    custody = db.session.scalars(db.select(EvidenceAuditLog).join(Evidence).where(
        Evidence.case_id == case_id)).all()
    for row in [*derived, *custody]:
        for column in row.__table__.columns:
            values.append(str(getattr(row, column.name, "") or ""))
    return " ".join(values).lower()


def _keys(value):
    if isinstance(value, dict):
        for key, child in value.items():
            yield str(key).lower()
            yield from _keys(child)
    elif isinstance(value, list):
        for child in value:
            yield from _keys(child)


def test_real_packages_complete_offline_pipeline_with_isolation_traceability_and_reruns(app, tmp_path, monkeypatch):
    generated = {label: _generate(tmp_path, label, scenario) for label, scenario in SCENARIOS}
    results = {}
    for label, _scenario in SCENARIOS:
        package_path, evaluation_path = generated[label]
        case, raw, manifest, imported, pipeline = _consume_offline(package_path, label)
        evidence = db.session.scalars(db.select(Evidence).where(Evidence.case_id == case.id).order_by(Evidence.id)).all()
        parsing = db.session.scalars(db.select(ParsingRun).join(Evidence).where(Evidence.case_id == case.id)).all()
        events = db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id == case.id)).all()
        timeline = db.session.scalars(db.select(TimelineEntry).join(NormalizedEvent).where(
            NormalizedEvent.case_id == case.id).order_by(TimelineEntry.sequence_number)).all()
        findings = db.session.scalars(db.select(ForensicFinding).where(ForensicFinding.case_id == case.id)).all()
        links = db.session.scalars(db.select(MeridianPackageArtifactImport).join(MeridianPackageImport).where(
            MeridianPackageImport.case_id == case.id)).all()
        custody = db.session.scalars(db.select(EvidenceAuditLog).join(Evidence).where(Evidence.case_id == case.id)).all()

        assert imported["status"] == "COMPLETE" and pipeline["status"] == "Completed"
        assert len(evidence) == len(links) == len(manifest["artifacts"])
        assert all(row.integrity_status == "Verified" for row in evidence)
        assert all(row.source_sha256 == row.evidence.sha256_hash for row in links)
        assert all(row.status in {"Completed", "Completed With Warnings"} for row in parsing)
        assert len(events) == sum(row.parsed_records for row in parsing) == len(timeline)
        assert all(row.evidence.case_id == case.id for row in events)
        assert [(row.displayed_timestamp, row.normalized_event_id) for row in timeline] == sorted(
            (row.displayed_timestamp, row.normalized_event_id) for row in timeline)
        assert len(custody) >= len(evidence)
        assert not (PROHIBITED_KEYS & set(_keys(manifest)))
        database_text = _database_text(case.id)
        assert all(field not in database_text for field in ("ground_truth", "expected_label", "expected_prediction", "scenario_id"))

        coverage = []
        by_evidence = {row.evidence_id: row for row in parsing}
        for link in links:
            run = by_evidence[link.evidence_id]
            coverage.append({"category": link.source_category, "present": True,
                             "parser": run.parser_name, "status": run.status,
                             "events": run.parsed_records, "limitation": None})

        trace = None
        if findings:
            finding = next((row for row in findings if row.event_links), None)
            assert finding is not None
            event = finding.event_links[0].normalized_event
            artifact = next(row for row in links if row.evidence_id == event.evidence_id)
            trace = {"finding": finding.finding_number, "event": event.event_number,
                     "evidence": event.evidence.evidence_number, "artifact": artifact.artifact_id,
                     "package": artifact.package_import.package_id}

        original_event_ids = [row.id for row in events]
        second = run_forensic_pipeline(case, db.session.scalar(db.select(User).where(User.username == "test-admin")))
        assert second["parsing"]["reused"] == len(evidence) and second["parsing"]["completed"] == 0
        assert db.session.scalars(db.select(NormalizedEvent.id).where(NormalizedEvent.case_id == case.id).order_by(NormalizedEvent.id)).all() == original_event_ids
        assert len(case.timeline_runs) == len(case.detection_runs) == 2
        assert second["detection"]["findings"] == pipeline["detection"]["findings"]

        evaluation = json.loads(evaluation_path.read_text(encoding="utf-8"))  # evaluation-only, after analysis
        results[label] = {"run_id": evaluation["run_id"], "seed": evaluation["seed"],
                          "package_id": imported["package_id"], "manifest_sha256": manifest["manifest_sha256"],
                          "package_sha256": hashlib.sha256(raw).hexdigest(), "case_id": case.id,
                          "import_id": imported["import_id"], "artifacts": len(manifest["artifacts"]),
                          "filenames": [row["filename"] for row in manifest["artifacts"]],
                          "evidence": len(evidence), "custody": len(custody), "parsed": len(events),
                          "timeline": len(timeline), "rules": pipeline["detection"]["rules"],
                          "rules_triggered": pipeline["detection"]["rules_triggered"],
                          "findings": pipeline["detection"]["findings"],
                          "finding_categories": sorted({row.category for row in findings}),
                          "coverage": coverage, "trace": trace}

    print("PASS_C_COUNTS=" + json.dumps(results, sort_keys=True))
    assert results["incident"]["trace"] is not None, results

    original = generated["normal"][0].read_bytes()
    source = ZipFile(BytesIO(original))
    artifact_name = next(name for name in source.namelist() if name != MANIFEST_NAME)
    tampered = BytesIO()
    with ZipFile(tampered, "w") as destination:
        for name in source.namelist():
            content = source.read(name)
            destination.writestr(name, content + b"tampered" if name == artifact_name else content)
    parser_calls = {"count": 0}
    monkeypatch.setattr("app.services.parsing_service.parser_for",
                        lambda _extension: parser_calls.__setitem__("count", parser_calls["count"] + 1))
    state_before = tuple(db.session.scalar(db.select(db.func.count(model.id)))
                         for model in (Evidence, NormalizedEvent, TimelineEntry, ForensicFinding))
    with pytest.raises(MeridianImportError):
        validate_package(BytesIO(tampered.getvalue()))
    assert parser_calls["count"] == 0
    assert state_before == tuple(db.session.scalar(db.select(db.func.count(model.id)))
                                 for model in (Evidence, NormalizedEvent, TimelineEntry, ForensicFinding))
