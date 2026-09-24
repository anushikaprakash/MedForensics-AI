"""Phase 4 lifecycle integration for Phase 5 composed scenario runs."""

from datetime import datetime, timezone
import json

from app.extensions import db
from app.security.audit import record_event

from .foundation import MeridianDomain
from .models import SimulationSession, TelemetryRecord
from .normal_behavior import GENERATOR_VERSION as NORMAL_GENERATOR_VERSION
from .run_management import (
    SimulationRunError, _configuration_from_snapshot, _configuration_snapshot,
    _sha256, domain_fingerprint, event_stream_digest,
    transition_normal_run,
)
from .services import _reference
from .scenario_engine import (
    SCENARIO_ENGINE_VERSION, ScenarioConfiguration, generate_scenario_activity,
    prepare_scenario,
)
from .scenario_library import scenario_definition


SCENARIO_RUN_MODE = "Composed Scenario"


def _fingerprint(snapshot, definition, domain_version, domain_digest):
    return _sha256({
        "configuration": snapshot, "scenario_id": definition.scenario_id,
        "scenario_version": definition.version,
        "scenario_engine_version": SCENARIO_ENGINE_VERSION,
        "normal_generator_version": NORMAL_GENERATOR_VERSION,
        "domain_version": domain_version, "domain_fingerprint": domain_digest,
    })


def create_scenario_run(hospital, config: ScenarioConfiguration, actor=None):
    domain = MeridianDomain(hospital)
    definition = scenario_definition(config.scenario_id)
    control = prepare_scenario(config, domain)
    snapshot = _configuration_snapshot(config.normal)
    snapshot["scenario_parameters"] = control
    domain_data = domain.manifest()
    digest = domain_fingerprint(domain)
    run = SimulationSession(
        session_reference=_reference("session", "SIM"), hospital_id=hospital.id,
        case_id=None, scenario_code=definition.scenario_id,
        scenario_version=definition.version, random_seed=config.normal.seed,
        speed_multiplier="Instant", batch_size=10, auto_ingest=False,
        auto_parse=False, auto_timeline=False, auto_detection=False,
        status="Created", current_simulated_time=config.normal.start,
        generated_event_count=0, ingested_event_count=0, error_count=0,
        created_by_id=getattr(actor, "id", None),
        created_by=getattr(actor, "display_name", None) or "Local Scenario Run Manager",
        run_mode=SCENARIO_RUN_MODE,
        configuration_json=json.dumps(snapshot, sort_keys=True, separators=(",", ":")),
        simulation_start=config.normal.start,
        requested_duration_seconds=int(config.normal.duration.total_seconds()),
        event_volume=config.normal.volume,
        generator_version=SCENARIO_ENGINE_VERSION,
        domain_version=domain_data["environment"]["version"],
        domain_fingerprint=digest,
        reproducibility_fingerprint=_fingerprint(
            snapshot, definition, domain_data["environment"]["version"], digest,
        ),
        is_synthetic=True,
    )
    db.session.add(run)
    db.session.commit()
    record_event(
        "Scenario simulation run created", "Digital Twin", user=actor,
        target_type="SimulationSession", target_id=run.id,
        target_reference=run.session_reference,
        details={"scenario_id": definition.scenario_id, "scenario_version": definition.version, "seed": run.random_seed},
    )
    from .ground_truth import create_manifest_draft
    create_manifest_draft(run, control, actor)
    return run


def _configuration_for_run(run):
    try:
        snapshot = json.loads(run.configuration_json)
        control = snapshot["scenario_parameters"]
    except (TypeError, KeyError, json.JSONDecodeError) as error:
        raise SimulationRunError("The saved scenario configuration is invalid.") from error
    normal = _configuration_from_snapshot(snapshot)
    return ScenarioConfiguration(
        scenario_id=run.scenario_code, normal=normal,
        intensity=control["intensity"],
        incident_offset_seconds=control["incident_offset_seconds"],
        target_user_id=control["target_user_id"],
        target_system_id=control["target_system_id"],
        target_device_id=control["target_device_id"],
    )


def execute_scenario_run(run, actor=None, *, generator=generate_scenario_activity):
    if run.run_mode != SCENARIO_RUN_MODE:
        raise SimulationRunError("Only composed scenario runs use this execution service.")
    transition_normal_run(run, "Running")
    run.started_at = datetime.now(timezone.utc)
    db.session.commit()
    record_event(
        "Scenario simulation run started", "Digital Twin", user=actor,
        target_type="SimulationSession", target_id=run.id,
        target_reference=run.session_reference,
        details={"scenario_id": run.scenario_code, "reproducibility_fingerprint": run.reproducibility_fingerprint},
    )
    try:
        definition = scenario_definition(run.scenario_code)
        domain = MeridianDomain(run.hospital)
        if run.generator_version != SCENARIO_ENGINE_VERSION or run.scenario_version != definition.version:
            raise SimulationRunError("The saved scenario engine or definition version is unavailable.")
        if run.domain_fingerprint != domain_fingerprint(domain):
            raise SimulationRunError("The saved domain definition is not the current domain.")
        output = generator(_configuration_for_run(run), domain)
        events = [{**event, "run_id": run.session_reference} for event in output.events]
        if not events:
            raise SimulationRunError("A scenario run must produce events.")
        run.generated_event_count = len(events)
        # Publish an application-owned telemetry stream. MedForensics reads this
        # only through Meridian's authenticated API; the databases stay separate.
        existing = db.session.scalar(db.select(db.func.count(TelemetryRecord.id)).where(TelemetryRecord.session_id == run.id))
        if not existing:
            for sequence, item in enumerate(events, 1):
                action = str(item.get("action") or "OBSERVED")
                result = str(item.get("result") or "")
                upper = action.upper()
                if any(word in upper for word in ("RANSOM", "MALWARE", "EXFIL", "CHECKSUM_MISMATCH")):
                    severity = "Critical"
                elif any(word in upper for word in ("SUSPICIOUS", "ANOMALY", "HIGH_VOLUME", "BULK", "FAILURE", "ALERT", "MISMATCH")):
                    severity = "High"
                elif result in {"DENIED", "CONFLICTING", "INCOMPLETE"}:
                    severity = "Medium"
                else:
                    severity = "Informational"
                metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
                db.session.add(TelemetryRecord(
                    session_id=run.id, sequence_number=sequence,
                    # Event ids generated from a deterministic seed can repeat in a later
                    # simulation run. The live feed needs a globally unique observable id
                    # so the collector can deduplicate retries without dropping new runs.
                    event_identifier=f"{run.session_reference}:{item.get('event_id') or sequence}",
                    source_type=str(item.get("source_type") or "System")[:30],
                    source_reference=str(item.get("target_system_id") or item.get("source_id") or "MERIDIAN")[:30],
                    simulated_timestamp=item.get("timestamp"),
                    event_category=str(item.get("category") or "Other")[:40],
                    event_action=action[:150], severity=severity,
                    username=str(item.get("actor_id"))[:150] if item.get("actor_id") else None,
                    hostname=str(item.get("source_id"))[:150] if item.get("source_id") else None,
                    device_id=str(item.get("source_id"))[:150] if item.get("source_type") == "Medical Device" else None,
                    message=str(item.get("message") or action)[:4000],
                    payload_json=json.dumps({"synthetic": True, "metadata": metadata}, sort_keys=True, default=str),
                    ingestion_status="Generated",
                ))
        run.event_stream_digest = event_stream_digest(events)
        run.current_simulated_time = events[-1]["timestamp"]
        run.completed_at = datetime.now(timezone.utc)
        run.failure_summary = None
        from .ground_truth import finalize_manifest
        finalize_manifest(run.ground_truth_manifest, events, actor)
        transition_normal_run(run, "Completed")
        db.session.commit()
        record_event(
            "Scenario simulation run completed", "Digital Twin", user=actor,
            target_type="SimulationSession", target_id=run.id,
            target_reference=run.session_reference,
            details={"scenario_id": run.scenario_code, "event_count": len(events), "event_stream_digest": run.event_stream_digest},
        )
        return events
    except Exception as error:
        db.session.rollback()
        run = db.session.get(SimulationSession, run.id)
        if run.status == "Running":
            transition_normal_run(run, "Failed")
        run.completed_at = datetime.now(timezone.utc)
        run.error_count += 1
        run.generated_event_count = 0
        run.event_stream_digest = None
        run.failure_summary = f"{type(error).__name__}: scenario generator execution failed"
        db.session.commit()
        from .ground_truth import discard_draft_manifest
        discard_draft_manifest(run)
        record_event(
            "Scenario simulation run failed", "Digital Twin", "Failed", user=actor,
            target_type="SimulationSession", target_id=run.id,
            target_reference=run.session_reference,
            details={"scenario_id": run.scenario_code, "failure_type": type(error).__name__},
        )
        raise SimulationRunError("Scenario simulation run failed; inspect its safe failure summary.") from error


def reproduce_scenario_run(run, actor=None):
    if run.status != "Completed" or run.run_mode != SCENARIO_RUN_MODE:
        raise SimulationRunError("Only completed composed scenario runs can be reproduced.")
    domain = MeridianDomain(run.hospital)
    if run.generator_version != SCENARIO_ENGINE_VERSION or run.domain_fingerprint != domain_fingerprint(domain):
        raise SimulationRunError("Historical scenario engine or domain reproduction is unavailable.")
    output = generate_scenario_activity(_configuration_for_run(run), domain)
    events = [{**event, "run_id": run.session_reference} for event in output.events]
    digest = event_stream_digest(events)
    matches = digest == run.event_stream_digest and len(events) == run.generated_event_count
    record_event(
        "Scenario simulation reproduction requested", "Digital Twin",
        "Success" if matches else "Failed", user=actor,
        target_type="SimulationSession", target_id=run.id,
        target_reference=run.session_reference,
        details={"scenario_id": run.scenario_code, "matches": matches, "event_count": len(events), "event_stream_digest": digest},
    )
    return {"run_id": run.session_reference, "scenario_id": run.scenario_code, "matches": matches, "event_count": len(events), "event_stream_digest": digest, "events": events}


def scenario_run_summary(run):
    snapshot = json.loads(run.configuration_json)
    return {
        "run_id": run.session_reference, "scenario_id": run.scenario_code,
        "scenario_version": run.scenario_version, "status": run.status,
        "seed": run.random_seed, "duration_seconds": run.requested_duration_seconds,
        "volume": run.event_volume, "event_count": run.generated_event_count,
        "scenario_engine_version": run.generator_version,
        "domain_version": run.domain_version,
        "reproducibility_fingerprint": run.reproducibility_fingerprint,
        "event_stream_digest": run.event_stream_digest,
        "scenario_parameters": snapshot["scenario_parameters"],
        "failure_summary": run.failure_summary, "synthetic": run.is_synthetic,
    }
