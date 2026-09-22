"""Durable lifecycle and reproducibility management for Phase 3 normal runs."""

from datetime import datetime, timedelta, timezone
import hashlib
import json

from app.extensions import db
from app.security.audit import record_event

from .foundation import MeridianDomain
from .models import SimulationSession
from .normal_behavior import (
    GENERATOR_VERSION, NormalBehaviourConfiguration, generate_normal_activity,
    serialize_normal_events, validate_normal_configuration,
)
from .services import _reference


NORMAL_RUN_MODE = "Normal Baseline"
NORMAL_RUN_CODE = "NORMAL-BASELINE"
VALID_TRANSITIONS = {
    "Created": {"Running"},
    "Running": {"Completed", "Failed"},
    "Completed": set(),
    "Failed": set(),
}


class SimulationRunError(RuntimeError):
    """Raised when a run lifecycle or reproduction operation cannot proceed."""


def _canonical_bytes(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def _sha256(value) -> str:
    return hashlib.sha256(_canonical_bytes(value)).hexdigest()


def _configuration_snapshot(config: NormalBehaviourConfiguration) -> dict:
    return {
        "seed": config.seed,
        "start": config.start.astimezone(timezone.utc).isoformat(),
        "duration_seconds": int(config.duration.total_seconds()),
        "volume": config.volume,
        "department_ids": sorted(config.department_ids),
        "user_ids": sorted(config.user_ids),
        "system_ids": sorted(config.system_ids),
        "device_ids": sorted(config.device_ids),
    }


def _configuration_from_snapshot(snapshot: dict) -> NormalBehaviourConfiguration:
    try:
        return NormalBehaviourConfiguration(
            seed=int(snapshot["seed"]),
            start=datetime.fromisoformat(snapshot["start"]),
            duration=timedelta(seconds=int(snapshot["duration_seconds"])),
            volume=str(snapshot["volume"]),
            department_ids=tuple(snapshot["department_ids"]),
            user_ids=tuple(snapshot["user_ids"]),
            system_ids=tuple(snapshot["system_ids"]),
            device_ids=tuple(snapshot["device_ids"]),
        )
    except (KeyError, TypeError, ValueError) as error:
        raise SimulationRunError("The saved run configuration is invalid.") from error


def domain_fingerprint(domain: MeridianDomain) -> str:
    """Hash stable simulation-domain content, not database or evidence state."""
    return _sha256(domain.manifest())


def reproducibility_fingerprint(snapshot, *, domain_version, domain_digest) -> str:
    return _sha256({
        "configuration": snapshot,
        "domain_version": domain_version,
        "domain_fingerprint": domain_digest,
        "generator_version": GENERATOR_VERSION,
    })


def event_stream_digest(events) -> str:
    """Hash stable event content; this is not a forensic evidence hash."""
    stable_events = [{key: value for key, value in event.items() if key != "run_id"} for event in events]
    return _sha256(serialize_normal_events(stable_events))


def transition_normal_run(run: SimulationSession, new_status: str) -> None:
    allowed = VALID_TRANSITIONS.get(run.status, set())
    if new_status not in allowed:
        raise SimulationRunError(f"Invalid normal-run transition: {run.status} to {new_status}.")
    run.status = new_status


def create_normal_run(hospital, config: NormalBehaviourConfiguration, actor=None) -> SimulationSession:
    """Validate first, then persist an immutable normal-run configuration snapshot."""
    domain = MeridianDomain(hospital)
    validate_normal_configuration(config, domain.manifest())
    snapshot = _configuration_snapshot(config)
    domain_data = domain.manifest()
    domain_digest = domain_fingerprint(domain)
    fingerprint = reproducibility_fingerprint(
        snapshot, domain_version=domain_data["environment"]["version"], domain_digest=domain_digest,
    )
    run = SimulationSession(
        session_reference=_reference("session", "SIM"),
        hospital_id=hospital.id,
        case_id=None,
        scenario_code=NORMAL_RUN_CODE,
        scenario_version=GENERATOR_VERSION,
        random_seed=config.seed,
        speed_multiplier="Instant",
        batch_size=10,
        auto_ingest=False,
        auto_parse=False,
        auto_timeline=False,
        auto_detection=False,
        status="Created",
        current_simulated_time=config.start,
        generated_event_count=0,
        ingested_event_count=0,
        error_count=0,
        created_by_id=getattr(actor, "id", None),
        created_by=getattr(actor, "display_name", None) or "Local Normal Run Manager",
        run_mode=NORMAL_RUN_MODE,
        configuration_json=json.dumps(snapshot, sort_keys=True, separators=(",", ":")),
        simulation_start=config.start,
        requested_duration_seconds=int(config.duration.total_seconds()),
        event_volume=config.volume,
        generator_version=GENERATOR_VERSION,
        domain_version=domain_data["environment"]["version"],
        domain_fingerprint=domain_digest,
        reproducibility_fingerprint=fingerprint,
        is_synthetic=True,
    )
    db.session.add(run)
    db.session.commit()
    record_event(
        "Normal simulation run created", "Digital Twin", user=actor,
        target_type="SimulationSession", target_id=run.id,
        target_reference=run.session_reference,
        details={"mode": NORMAL_RUN_MODE, "seed": config.seed, "volume": config.volume},
    )
    from .ground_truth import create_manifest_draft
    create_manifest_draft(run, {}, actor)
    return run


def _run_configuration(run: SimulationSession) -> NormalBehaviourConfiguration:
    try:
        snapshot = json.loads(run.configuration_json)
    except (TypeError, json.JSONDecodeError) as error:
        raise SimulationRunError("The saved run configuration is invalid.") from error
    config = _configuration_from_snapshot(snapshot)
    validate_normal_configuration(config, MeridianDomain(run.hospital).manifest())
    return config


def execute_normal_run(run: SimulationSession, actor=None, *, generator=generate_normal_activity) -> list[dict]:
    """Execute a Created run exactly once and retain safe failure metadata."""
    if run.run_mode != NORMAL_RUN_MODE:
        raise SimulationRunError("Only normal baseline runs use this execution service.")
    transition_normal_run(run, "Running")
    run.started_at = datetime.now(timezone.utc)
    db.session.commit()
    record_event(
        "Normal simulation run started", "Digital Twin", user=actor,
        target_type="SimulationSession", target_id=run.id,
        target_reference=run.session_reference,
        details={"reproducibility_fingerprint": run.reproducibility_fingerprint},
    )
    try:
        domain = MeridianDomain(run.hospital)
        config = _run_configuration(run)
        if run.generator_version != GENERATOR_VERSION:
            raise SimulationRunError("The saved generator version is not available.")
        if run.domain_fingerprint != domain_fingerprint(domain):
            raise SimulationRunError("The saved domain definition is not the current domain.")
        generated = generator(config, domain)
        events = [{**event, "run_id": run.session_reference} for event in generated]
        digest = event_stream_digest(events)
        run.generated_event_count = len(events)
        run.event_stream_digest = digest
        run.current_simulated_time = events[-1]["timestamp"] if events else config.start
        run.completed_at = datetime.now(timezone.utc)
        run.failure_summary = None
        from .ground_truth import finalize_manifest
        finalize_manifest(run.ground_truth_manifest, events, actor)
        transition_normal_run(run, "Completed")
        db.session.commit()
        record_event(
            "Normal simulation run completed", "Digital Twin", user=actor,
            target_type="SimulationSession", target_id=run.id,
            target_reference=run.session_reference,
            details={"event_count": len(events), "event_stream_digest": digest},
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
        run.failure_summary = f"{type(error).__name__}: normal generator execution failed"
        db.session.commit()
        from .ground_truth import discard_draft_manifest
        discard_draft_manifest(run)
        record_event(
            "Normal simulation run failed", "Digital Twin", "Failed", user=actor,
            target_type="SimulationSession", target_id=run.id,
            target_reference=run.session_reference,
            details={"failure_type": type(error).__name__},
        )
        raise SimulationRunError("Normal simulation run failed; inspect its safe failure summary.") from error


def reproduce_normal_run(run: SimulationSession, actor=None) -> dict:
    """Regenerate a completed current-version run and verify its stable digest."""
    if run.status != "Completed" or run.run_mode != NORMAL_RUN_MODE:
        raise SimulationRunError("Only completed normal baseline runs can be reproduced.")
    if run.generator_version != GENERATOR_VERSION:
        raise SimulationRunError("Historical generator version reproduction is unavailable.")
    domain = MeridianDomain(run.hospital)
    if run.domain_fingerprint != domain_fingerprint(domain):
        raise SimulationRunError("Historical domain reproduction is unavailable.")
    events = [
        {**event, "run_id": run.session_reference}
        for event in generate_normal_activity(_run_configuration(run), domain)
    ]
    digest = event_stream_digest(events)
    matches = digest == run.event_stream_digest and len(events) == run.generated_event_count
    record_event(
        "Normal simulation reproduction requested", "Digital Twin",
        "Success" if matches else "Failed", user=actor,
        target_type="SimulationSession", target_id=run.id,
        target_reference=run.session_reference,
        details={"matches": matches, "event_count": len(events), "event_stream_digest": digest},
    )
    return {"run_id": run.session_reference, "matches": matches, "event_count": len(events), "event_stream_digest": digest, "events": events}


def run_summary(run: SimulationSession) -> dict:
    return {
        "run_id": run.session_reference,
        "mode": run.run_mode,
        "status": run.status,
        "seed": run.random_seed,
        "duration_seconds": run.requested_duration_seconds,
        "volume": run.event_volume,
        "event_count": run.generated_event_count,
        "generator_version": run.generator_version,
        "domain_version": run.domain_version,
        "domain_fingerprint": run.domain_fingerprint,
        "reproducibility_fingerprint": run.reproducibility_fingerprint,
        "event_stream_digest": run.event_stream_digest,
        "failure_summary": run.failure_summary,
        "synthetic": run.is_synthetic,
        "configuration": json.loads(run.configuration_json),
    }
