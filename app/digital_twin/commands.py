"""Development/test-only digital-twin CLI setup."""

import click
import json
from datetime import datetime, timedelta
from flask import current_app

from app.extensions import db

from .services import DigitalTwinServiceError, setup_demo_hospital


def register_digital_twin_commands(app):
    @app.cli.command("generate-synthetic-evidence")
    @click.argument("run_id")
    def generate_synthetic_evidence(run_id):
        """Generate or byte-verify parser-compatible artifacts for a completed run."""
        if current_app.config.get("ENVIRONMENT_NAME") not in {"development", "testing"}:
            raise click.ClickException("Synthetic evidence generation is restricted to development and testing.")
        from .evidence_generation import EvidenceGenerationError, generate_evidence_artifacts, run_artifact_directory
        from .models import SimulationSession
        run = db.session.scalar(db.select(SimulationSession).where(SimulationSession.session_reference == run_id))
        if run is None:
            raise click.ClickException("Simulation run was not found.")
        try:
            result = generate_evidence_artifacts(run)
        except EvidenceGenerationError as error:
            raise click.ClickException(str(error)) from error
        result = {**result, "artifact_directory": str(run_artifact_directory(run_id))}
        click.echo(json.dumps(result, indent=2, sort_keys=True))

    @app.cli.command("show-artifact-manifest")
    @click.argument("run_id")
    def show_artifact_manifest(run_id):
        """Display the operational, label-free artifact manifest."""
        if current_app.config.get("ENVIRONMENT_NAME") not in {"development", "testing"}:
            raise click.ClickException("Artifact inspection is restricted to development and testing.")
        from .evidence_generation import EvidenceGenerationError, load_artifact_manifest, run_artifact_directory
        try:
            result = load_artifact_manifest(run_id)
        except EvidenceGenerationError as error:
            raise click.ClickException(str(error)) from error
        click.echo(json.dumps({**result, "artifact_directory": str(run_artifact_directory(run_id))}, indent=2, sort_keys=True))

    @app.cli.command("verify-synthetic-evidence")
    @click.argument("run_id")
    def verify_synthetic_evidence(run_id):
        """Recalculate every pre-ingestion artifact-content SHA-256."""
        if current_app.config.get("ENVIRONMENT_NAME") not in {"development", "testing"}:
            raise click.ClickException("Artifact verification is restricted to development and testing.")
        from .evidence_generation import EvidenceGenerationError, verify_evidence_artifacts
        try:
            result = verify_evidence_artifacts(run_id)
        except EvidenceGenerationError as error:
            raise click.ClickException(str(error)) from error
        click.echo(json.dumps(result, indent=2, sort_keys=True))
        if not result["verified"]:
            raise click.ClickException("One or more generated artifacts failed verification.")

    @app.cli.command("parse-synthetic-artifact")
    @click.argument("run_id")
    @click.argument("filename")
    def parse_synthetic_artifact(run_id, filename):
        """Developer round-trip preview through the existing parser; writes no events."""
        if current_app.config.get("ENVIRONMENT_NAME") not in {"development", "testing"}:
            raise click.ClickException("Artifact parser preview is restricted to development and testing.")
        from pathlib import Path
        from types import SimpleNamespace
        from app.parsers import parser_for
        from .evidence_generation import EvidenceGenerationError, load_artifact_manifest, run_artifact_directory
        manifest = load_artifact_manifest(run_id)
        allowed = {row["filename"]: row for row in manifest["artifacts"]}
        if filename not in allowed or Path(filename).name != filename:
            raise click.ClickException("Select an artifact filename from this run's manifest.")
        path = (run_artifact_directory(run_id) / filename).resolve()
        try:
            result = parser_for(path.suffix).parse(SimpleNamespace(source_system="Meridian Care Hospital Digital Twin"), path)
        except (ValueError, EvidenceGenerationError) as error:
            raise click.ClickException(str(error)) from error
        click.echo(json.dumps({"filename": filename, "parser": allowed[filename]["parser"],
                               "total_records": result.total_records, "parsed_records": result.parsed_records,
                               "skipped_records": result.skipped_records, "warnings": result.warnings,
                               "preview": [{key: (value.isoformat() if hasattr(value, "isoformat") else value)
                                            for key, value in row.items()} for row in result.events[:3]]},
                              indent=2, sort_keys=True))

    @app.cli.command("show-ground-truth")
    @click.argument("run_id")
    def show_ground_truth(run_id):
        """Development-only protected manifest inspection."""
        if current_app.config.get("ENVIRONMENT_NAME") not in {"development", "testing"}:
            raise click.ClickException("Ground-truth inspection is restricted to development and testing.")
        from .models import SimulationSession
        run = db.session.scalar(db.select(SimulationSession).where(SimulationSession.session_reference == run_id))
        if run is None or run.ground_truth_manifest is None:
            raise click.ClickException("Ground-truth manifest was not found.")
        manifest = run.ground_truth_manifest
        if manifest.status != "FINALIZED":
            raise click.ClickException("Ground-truth manifest is not finalized.")
        result = {"manifest_reference": manifest.manifest_reference, "status": manifest.status,
                  "integrity_sha256": manifest.integrity_sha256,
                  "content": json.loads(manifest.truth_json)}
        click.echo(json.dumps(result, indent=2, sort_keys=True))

    @app.cli.command("verify-ground-truth")
    @click.argument("run_id")
    def verify_ground_truth_command(run_id):
        """Verify a protected experiment-integrity digest."""
        if current_app.config.get("ENVIRONMENT_NAME") not in {"development", "testing"}:
            raise click.ClickException("Ground-truth verification is restricted to development and testing.")
        from .ground_truth import verify_manifest
        from .models import SimulationSession
        run = db.session.scalar(db.select(SimulationSession).where(SimulationSession.session_reference == run_id))
        if run is None or run.ground_truth_manifest is None:
            raise click.ClickException("Ground-truth manifest was not found.")
        manifest = run.ground_truth_manifest
        verified = verify_manifest(manifest)
        click.echo(json.dumps({"manifest_reference": manifest.manifest_reference,
                               "integrity_sha256": manifest.integrity_sha256,
                               "verified": verified}, indent=2, sort_keys=True))
        if not verified:
            raise click.ClickException("Ground-truth manifest integrity verification failed.")

    @app.cli.command("check-scenario-leakage")
    @click.argument("run_id")
    def check_scenario_leakage(run_id):
        """Reproduce a run and recursively enforce the evidence/truth boundary."""
        if current_app.config.get("ENVIRONMENT_NAME") not in {"development", "testing"}:
            raise click.ClickException("Leakage checks are restricted to development and testing.")
        from .ground_truth import assert_evidence_events_are_truth_free
        from .models import SimulationSession
        from .scenario_runs import reproduce_scenario_run
        run = db.session.scalar(db.select(SimulationSession).where(SimulationSession.session_reference == run_id))
        if run is None or run.run_mode != "Composed Scenario":
            raise click.ClickException("Composed scenario run was not found.")
        result = reproduce_scenario_run(run)
        assert_evidence_events_are_truth_free(result["events"])
        click.echo(json.dumps({"run_id": run_id, "event_count": len(result["events"]),
                               "truth_fields_found": 0, "passed": True}, indent=2, sort_keys=True))

    @app.cli.command("list-scenarios")
    def list_scenarios():
        """List operational Phase 5 synthetic scenarios."""
        from .scenario_library import scenario_manifest
        click.echo(json.dumps(scenario_manifest(), indent=2, sort_keys=True))

    @app.cli.command("run-scenario")
    @click.option("--scenario", "scenario_id", required=True)
    @click.option("--seed", type=int, default=42, show_default=True)
    @click.option("--start", default="2026-08-01T08:00:00+00:00", show_default=True)
    @click.option("--duration-minutes", type=int, default=60, show_default=True)
    @click.option("--volume", type=click.Choice(("LOW", "MEDIUM", "HIGH")), default="LOW", show_default=True)
    @click.option("--intensity", type=click.Choice(("LOW", "MEDIUM", "HIGH")), default="MEDIUM", show_default=True)
    @click.option("--incident-offset-seconds", type=int)
    @click.option("--target-user")
    @click.option("--target-system")
    @click.option("--target-device")
    @click.option("--show-events", is_flag=True, help="Include the generated in-memory event stream in the JSON output.")
    def run_scenario(scenario_id, seed, start, duration_minutes, volume, intensity,
                     incident_offset_seconds, target_user, target_system, target_device, show_events):
        """Create and execute one durable composed scenario run."""
        if current_app.config.get("ENVIRONMENT_NAME") not in {"development", "testing"}:
            raise click.ClickException("Scenario execution is restricted to development and testing.")
        from .normal_behavior import NormalBehaviourConfiguration
        from .scenario_engine import ScenarioConfiguration, ScenarioValidationError
        from .scenario_library import ScenarioDefinitionError
        from .scenario_runs import create_scenario_run, execute_scenario_run, scenario_run_summary
        from .run_management import SimulationRunError
        try:
            normal = NormalBehaviourConfiguration(
                seed=seed, start=datetime.fromisoformat(start),
                duration=timedelta(minutes=duration_minutes), volume=volume,
            )
            config = ScenarioConfiguration(
                scenario_id=scenario_id, normal=normal, intensity=intensity,
                incident_offset_seconds=incident_offset_seconds,
                target_user_id=target_user, target_system_id=target_system,
                target_device_id=target_device,
            )
            hospital, _ = setup_demo_hospital()
            run = create_scenario_run(hospital, config)
            events = execute_scenario_run(run)
        except (ValueError, ScenarioDefinitionError, ScenarioValidationError, SimulationRunError) as error:
            raise click.ClickException(str(error)) from error
        result = scenario_run_summary(run)
        if show_events:
            from .normal_behavior import serialize_normal_events
            result["events"] = serialize_normal_events(events)
        click.echo(json.dumps(result, indent=2, sort_keys=True))

    @app.cli.command("show-scenario-run")
    @click.argument("run_id")
    def show_scenario_run(run_id):
        """Display retained metadata for one composed scenario run."""
        from .models import SimulationSession
        from .scenario_runs import SCENARIO_RUN_MODE, scenario_run_summary
        run = db.session.scalar(db.select(SimulationSession).where(SimulationSession.session_reference == run_id))
        if run is None or run.run_mode != SCENARIO_RUN_MODE:
            raise click.ClickException("Scenario simulation run was not found.")
        click.echo(json.dumps(scenario_run_summary(run), indent=2, sort_keys=True))

    @app.cli.command("reproduce-scenario-run")
    @click.argument("run_id")
    def reproduce_scenario_run_command(run_id):
        """Regenerate a completed scenario and compare its event digest."""
        from .models import SimulationSession
        from .run_management import SimulationRunError
        from .scenario_runs import SCENARIO_RUN_MODE, reproduce_scenario_run
        run = db.session.scalar(db.select(SimulationSession).where(SimulationSession.session_reference == run_id))
        if run is None or run.run_mode != SCENARIO_RUN_MODE:
            raise click.ClickException("Scenario simulation run was not found.")
        try:
            result = reproduce_scenario_run(run)
        except SimulationRunError as error:
            raise click.ClickException(str(error)) from error
        result.pop("events")
        click.echo(json.dumps(result, indent=2, sort_keys=True))

    @app.cli.command("run-normal-behaviour")
    @click.option("--seed", type=int, default=42, show_default=True)
    @click.option("--start", default="2026-08-01T08:00:00+00:00", show_default=True)
    @click.option("--duration-minutes", type=int, default=60, show_default=True)
    @click.option("--volume", type=click.Choice(("LOW", "MEDIUM", "HIGH")), default="LOW", show_default=True)
    def run_normal_behaviour(seed, start, duration_minutes, volume):
        """Create and execute one durable, reproducible normal baseline run."""
        if current_app.config.get("ENVIRONMENT_NAME") not in {"development", "testing"}:
            raise click.ClickException("Normal-run execution is restricted to development and testing.")
        from .normal_behavior import NormalBehaviourConfiguration, NormalBehaviourValidationError
        from .run_management import SimulationRunError, create_normal_run, execute_normal_run, run_summary
        try:
            config = NormalBehaviourConfiguration(
                seed=seed, start=datetime.fromisoformat(start),
                duration=timedelta(minutes=duration_minutes), volume=volume,
            )
            hospital, _ = setup_demo_hospital()
            run = create_normal_run(hospital, config)
            execute_normal_run(run)
        except (ValueError, NormalBehaviourValidationError, SimulationRunError) as error:
            raise click.ClickException(str(error)) from error
        click.echo(json.dumps(run_summary(run), indent=2, sort_keys=True))

    @app.cli.command("show-normal-run")
    @click.argument("run_id")
    def show_normal_run(run_id):
        """Display retained metadata for one normal baseline run."""
        from .models import SimulationSession
        from .run_management import NORMAL_RUN_MODE, run_summary
        run = db.session.scalar(db.select(SimulationSession).where(SimulationSession.session_reference == run_id))
        if run is None or run.run_mode != NORMAL_RUN_MODE:
            raise click.ClickException("Normal simulation run was not found.")
        click.echo(json.dumps(run_summary(run), indent=2, sort_keys=True))

    @app.cli.command("reproduce-normal-run")
    @click.argument("run_id")
    def reproduce_normal_run_command(run_id):
        """Regenerate a completed run and compare its event-stream digest."""
        from .models import SimulationSession
        from .run_management import NORMAL_RUN_MODE, SimulationRunError, reproduce_normal_run
        run = db.session.scalar(db.select(SimulationSession).where(SimulationSession.session_reference == run_id))
        if run is None or run.run_mode != NORMAL_RUN_MODE:
            raise click.ClickException("Normal simulation run was not found.")
        try:
            result = reproduce_normal_run(run)
        except SimulationRunError as error:
            raise click.ClickException(str(error)) from error
        result.pop("events")
        click.echo(json.dumps(result, indent=2, sort_keys=True))

    @app.cli.command("preview-normal-behaviour")
    @click.option("--seed", type=int, default=42, show_default=True)
    @click.option("--start", default="2026-08-01T08:00:00+00:00", show_default=True)
    @click.option("--duration-minutes", type=int, default=60, show_default=True)
    @click.option("--volume", type=click.Choice(("LOW", "MEDIUM", "HIGH")), default="LOW", show_default=True)
    def preview_normal_behaviour(seed, start, duration_minutes, volume):
        """Print a small in-memory normal-activity preview; writes nothing."""
        if current_app.config.get("ENVIRONMENT_NAME") not in {"development", "testing"}:
            raise click.ClickException("Normal-behaviour preview is restricted to development and testing.")
        from .normal_behavior import (
            NormalBehaviourConfiguration, NormalBehaviourValidationError,
            generate_normal_activity, serialize_normal_events,
        )
        try:
            start_at = datetime.fromisoformat(start)
            events = generate_normal_activity(NormalBehaviourConfiguration(
                seed=seed, start=start_at, duration=timedelta(minutes=duration_minutes), volume=volume,
            ))
        except (ValueError, NormalBehaviourValidationError) as error:
            raise click.ClickException(str(error)) from error
        click.echo(json.dumps(serialize_normal_events(events), indent=2, sort_keys=True))

    @app.cli.command("setup-digital-twin-demo")
    def setup_digital_twin_demo():
        """Idempotently create the synthetic hospital topology without starting it."""
        if current_app.config.get("ENVIRONMENT_NAME") not in {"development", "testing"}:
            raise click.ClickException("Digital-twin demo setup is restricted to development and testing.")
        try:
            hospital, created = setup_demo_hospital()
        except DigitalTwinServiceError as error:
            raise click.ClickException(str(error)) from error
        click.echo(
            f"{hospital.twin_reference} ready; created={created}; "
            f"systems={len(hospital.systems)}; devices={len(hospital.devices)}; status={hospital.status}."
        )

    @app.cli.command("validate-digital-twin")
    def validate_digital_twin():
        """Run controlled normal/ransomware pipelines with no external access."""
        if current_app.config.get("ENVIRONMENT_NAME") not in {"development", "testing"}:
            raise click.ClickException("Digital-twin validation is restricted to development and testing.")
        from app.models import DetectionRun, NormalizedEvent, TimelineRun
        from .models import TelemetryRecord
        from .services import advance_session, create_session, generate_session_report

        hospital, _ = setup_demo_hospital()
        for code in ("SIM-NORMAL-001", "SIM-RANSOM-001"):
            session = create_session(hospital, {
                "scenario_code": code, "speed_multiplier": "Instant", "random_seed": 42,
                "batch_size": 10, "auto_ingest": True, "auto_parse": True,
                "auto_timeline": True, "auto_detection": True,
            }, None)
            advance_session(session, None)
            report = generate_session_report(session, None)
            telemetry = db.session.scalars(db.select(TelemetryRecord).where(TelemetryRecord.session_id == session.id)).all()
            event_count = db.session.scalar(db.select(db.func.count(NormalizedEvent.id)).where(NormalizedEvent.case_id == session.case_id)) or 0
            timeline = db.session.scalar(db.select(TimelineRun).where(TimelineRun.case_id == session.case_id, TimelineRun.is_current.is_(True)))
            detection = db.session.scalar(db.select(DetectionRun).where(DetectionRun.case_id == session.case_id, DetectionRun.is_current.is_(True)))
            traceable = sum(bool(row.evidence_id and row.normalized_event_id) for row in telemetry)
            if not (
                session.status == "Completed" and telemetry and traceable == len(telemetry)
                and event_count == len(telemetry) and timeline and timeline.total_events == event_count
                and detection and report.pdf_sha256_hash and report.status.startswith("Completed")
            ):
                raise click.ClickException(f"{code} failed controlled pipeline validation.")
            click.echo(
                f"PASS {code}: session={session.session_reference}; case={session.case.case_number}; "
                f"telemetry={len(telemetry)}; evidence={len(session.batches)}; events={event_count}; "
                f"timeline={timeline.total_events}; findings={detection.findings_created}; "
                f"traceable={traceable}; report={report.run_reference}; pdf_sha256={report.pdf_sha256_hash}."
            )
