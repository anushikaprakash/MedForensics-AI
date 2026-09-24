"""Bounded monitoring worker commands."""

import json
import time

import click
from flask import current_app

from .services import collect_once, process_once


def register_monitoring_commands(app):
    @app.cli.command("monitoring-worker")
    @click.option("--once", is_flag=True, help="Run one bounded collect/process cycle.")
    def monitoring_worker(once):
        """Poll Meridian and process telemetry outside web request threads."""
        while True:
            collection = collect_once(); processing = process_once()
            click.echo(f"collection={collection} processing={processing}")
            if once:
                return
            time.sleep(max(1, int(current_app.config.get("MONITORING_POLL_INTERVAL_SECONDS", 10))))

    @app.cli.command("monitoring-demo")
    @click.option("--confirm-case", is_flag=True, help="Explicitly perform the human-confirmation step with the local Administrator.")
    @click.option("--mode", type=click.Choice(("normal", "incident")), default="incident", show_default=True)
    def monitoring_demo(confirm_case, mode):
        """Generate a Meridian scenario and exercise the bounded monitoring path."""
        from app.extensions import db
        from app.models import User
        from .models import IncidentCandidate
        from .services import create_case_from_incident, provider
        if confirm_case and mode != "incident":
            raise click.ClickException("Case confirmation is available only for incident mode.")
        generated = provider().trigger_demo(mode)
        totals = {"received": 0, "processed": 0, "incidents": 0}
        while True:
            collection = collect_once(); processing = process_once()
            totals["received"] += collection.get("received", 0)
            totals["processed"] += processing.get("processed", 0)
            totals["incidents"] += processing.get("incidents", 0)
            # Continue across pages even when the current page contains only
            # provider retries that were correctly deduplicated locally.
            if not collection.get("has_more", False):
                break
        case_number = None
        if confirm_case:
            incident = db.session.scalar(db.select(IncidentCandidate).where(IncidentCandidate.status == "New").order_by(IncidentCandidate.id.desc()))
            admin = db.session.scalar(db.select(User).where(User.role == "Administrator", User.is_active.is_(True)).order_by(User.id))
            if incident is None or admin is None:
                raise click.ClickException("A new incident and active Administrator are required for confirmation.")
            case_number = create_case_from_incident(incident, admin).case_number
        click.echo(json.dumps({"meridian": generated, **totals, "case": case_number}, sort_keys=True))
