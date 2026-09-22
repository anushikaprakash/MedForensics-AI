"""Guarded local CLI for deterministic scenario generation and execution."""

from pathlib import Path

import click
from flask import current_app

from app.extensions import db
from .models import Experiment, SyntheticScenario
from .scenario_registry import SCENARIOS
from .services import (
    ResearchServiceError, create_experiment, execute_experiment,
    generate_dataset, sync_scenarios,
)


def register_research_commands(app):
    @app.cli.command("research-generate-scenario")
    @click.option("--scenario", type=click.Choice(sorted(SCENARIOS)), required=True)
    @click.option("--seed", type=int, default=42, show_default=True)
    @click.option("--output", type=click.Path(path_type=Path), default=None)
    @click.option("--event-count", type=click.IntRange(1, 25000), default=None)
    @click.option("--confirm-overwrite", is_flag=True, help="Explicitly allow replacement in the target research directory.")
    def research_generate_scenario(scenario, seed, output, event_count, confirm_overwrite):
        """Generate evidence, ground truth, and manifests without running predictions."""
        try:
            result = generate_dataset(scenario, seed, output=output, overwrite=confirm_overwrite, target_event_count=event_count)
        except (ValueError, FileExistsError, ResearchServiceError) as error:
            raise click.ClickException(str(error)) from error
        click.echo(f"Generated {scenario} seed {seed}: {len(result['ground_truth']['expected_events'])} events, {len(result['evidence_manifest'])} evidence files.")
        click.echo(f"Research artifact directory: {result['directory']}")
        click.echo(f"Ground-truth SHA-256: {result['ground_truth_hash']}")
        click.echo(f"Synthetic dataset SHA-256: {result['dataset_hash']}")

    @app.cli.command("research-sync-scenarios")
    def research_sync_scenarios():
        """Synchronize the immutable code registry into scenario metadata records."""
        try: count = sync_scenarios()
        except Exception as error:
            db.session.rollback(); raise click.ClickException(str(error)) from error
        click.echo(f"Research scenario registry synchronized; {count} record(s) created.")

    @app.cli.command("research-run-experiment")
    @click.option("--scenario", type=click.Choice(sorted(SCENARIOS)), required=True)
    @click.option("--seed", type=int, default=42, show_default=True)
    @click.option("--name", required=True)
    @click.option("--runs", type=click.IntRange(1, 10), default=1)
    @click.option("--dataset-size", type=click.Choice(["Base", "Small", "Medium", "Large"]), default="Base")
    @click.option("--ai-mode", type=click.Choice(["Disabled", "Fake Provider"]), default="Fake Provider")
    @click.option("--with-report/--without-report", default=True)
    def research_run_experiment(scenario, seed, name, runs, dataset_size, ai_mode, with_report):
        """Create and execute a controlled local experiment; never calls paid AI."""
        modules = ["Parser", "Timeline", "Detection", "Claims", "AI"]
        if with_report: modules.append("Report")
        try:
            experiment = create_experiment(name=name, scenario_code=scenario, seed=seed, run_count=runs, dataset_size=dataset_size, ai_mode=ai_mode, replay_mode="Instant", modules=modules, created_by="Local Research CLI")
            execute_experiment(experiment)
        except ResearchServiceError as error:
            raise click.ClickException(str(error)) from error
        click.echo(f"{experiment.experiment_reference}: {experiment.status}")
        for run in experiment.runs:
            click.echo(f"{run.run_reference}: seed={run.random_seed} status={run.status} duration_ms={run.duration_ms}")

