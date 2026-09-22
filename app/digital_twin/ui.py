"""Read-only projections for the final Digital Twin investigator workspace."""

from collections import Counter
import hashlib
import json

from app.detection.services import latest_successful_run as latest_detection
from app.extensions import db
from app.models import Claim, Evidence, NormalizedEvent, ParsingRun
from app.timeline.services import latest_successful_run as latest_timeline

from .evidence_generation import EvidenceGenerationError, load_artifact_manifest, run_artifact_directory
from .foundation import MeridianDomain
from .models import EvidenceArtifactImport
from .normal_behavior import generate_normal_activity
from .registry import SCENARIOS as LEGACY_SCENARIOS
from .run_management import NORMAL_RUN_MODE, _run_configuration
from .scenario_engine import generate_scenario_activity
from .scenario_library import ScenarioDefinitionError, scenario_definition
from .scenario_runs import SCENARIO_RUN_MODE, _configuration_for_run


def scenario_display(run):
    try:
        item = scenario_definition(run.scenario_code)
        return {"id": item.scenario_id, "name": item.name,
                "description": item.description, "version": item.version}
    except ScenarioDefinitionError:
        item = LEGACY_SCENARIOS.get(run.scenario_code)
        return {"id": run.scenario_code,
                "name": item.name if item else "Historical Simulation",
                "description": item.description if item else "Historical synthetic run.",
                "version": run.scenario_version}


def run_configuration(run):
    try:
        value = json.loads(run.configuration_json or "{}")
    except (TypeError, json.JSONDecodeError):
        return {}
    value.pop("scenario_parameters", None)
    return value


def safe_event_preview(run, limit=12):
    """Regenerate current-version event dictionaries without persistence or audit."""
    try:
        if run.status != "Completed":
            events = []
        elif run.run_mode == SCENARIO_RUN_MODE:
            events = list(generate_scenario_activity(
                _configuration_for_run(run), MeridianDomain(run.hospital)
            ).events)
        elif run.run_mode == NORMAL_RUN_MODE:
            events = list(generate_normal_activity(
                _run_configuration(run), MeridianDomain(run.hospital)
            ))
        else:
            events = [{
                "timestamp": row.simulated_timestamp, "category": row.event_category,
                "action": row.event_action, "source_id": row.source_reference,
                "message": row.message,
            } for row in run.telemetry]
    except Exception:
        events = []
    categories = Counter(str(row.get("category") or "Other") for row in events)
    sources = Counter(str(row.get("source_id") or row.get("source_type") or "Unknown") for row in events)
    preview = [{
        "timestamp": row.get("timestamp"), "category": row.get("category") or "Other",
        "action": row.get("action") or "Recorded event",
        "source": row.get("source_id") or row.get("source_type") or "Unknown",
        "message": row.get("message") or "",
    } for row in events[:limit]]
    return {"total": len(events), "categories": categories.most_common(),
            "sources": sources.most_common(8), "preview": preview}


def artifact_state(run):
    try:
        manifest = load_artifact_manifest(run.session_reference)
        directory = run_artifact_directory(run.session_reference)
        manifest["integrity_verified"] = bool(manifest.get("artifacts")) and all(
            (directory / row["filename"]).is_file() and
            hashlib.sha256((directory / row["filename"]).read_bytes()).hexdigest() == row["content_sha256"]
            for row in manifest.get("artifacts", [])
        )
        return manifest
    except EvidenceGenerationError:
        return None


def linked_investigations(run):
    rows = db.session.scalars(
        db.select(EvidenceArtifactImport).where(
            EvidenceArtifactImport.simulation_session_id == run.id
        ).order_by(EvidenceArtifactImport.case_id, EvidenceArtifactImport.id)
    ).all()
    grouped = {}
    for row in rows:
        grouped.setdefault(row.case_id, {"case": row.case, "evidence_count": 0})
        grouped[row.case_id]["evidence_count"] += 1
    if run.case and run.case_id not in grouped:
        grouped[run.case_id] = {"case": run.case, "evidence_count": len(run.case.evidence_items)}
    results = []
    for value in grouped.values():
        case = value["case"]
        evidence = db.session.scalars(db.select(Evidence).where(Evidence.case_id == case.id)).all()
        successful = set(db.session.scalars(db.select(ParsingRun.evidence_id).where(
            ParsingRun.evidence_id.in_([item.id for item in evidence] or [-1]),
            ParsingRun.status.in_(("Completed", "Completed With Warnings")),
        )).all())
        timeline = latest_timeline(case.id)
        detection = latest_detection(case.id)
        results.append({
            **value, "integrity_verified": sum(item.integrity_status == "Verified" for item in evidence),
            "evidence_total": len(evidence), "parsed_evidence": len(successful),
            "event_count": db.session.scalar(db.select(db.func.count(NormalizedEvent.id)).where(
                NormalizedEvent.case_id == case.id)),
            "timeline": timeline, "detection": detection,
            "claim_count": db.session.scalar(db.select(db.func.count(Claim.id)).where(
                Claim.case_id == case.id)),
        })
    return results


def run_view(run):
    manifest = artifact_state(run)
    return {
        "scenario": scenario_display(run), "configuration": run_configuration(run),
        "events": safe_event_preview(run), "artifacts": manifest,
        "links": linked_investigations(run),
        "artifact_status": ("VERIFIED" if manifest.get("integrity_verified") else "INTEGRITY FAILED") if manifest else "NOT GENERATED",
    }
