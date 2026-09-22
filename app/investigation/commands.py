"""Phase 16 traceability, demo-readiness, and final diagnostic commands."""

import click

from app.extensions import db
from app.models import Case
from app.security.audit import record_event

from .demo import demo_readiness, prepare_final_demo, reset_final_demo
from .diagnostics import final_system_checks
from .traceability import verify_traceability


def register_investigation_commands(app):
    @app.cli.command("verify-traceability")
    @click.option("--case-id", type=int, default=None)
    def verify_traceability_command(case_id):
        """Check actual provenance links without repairing or printing evidence content."""
        if case_id is not None and db.session.get(Case, case_id) is None:
            raise click.ClickException("The selected case does not exist.")
        result = verify_traceability(case_id)
        click.echo(f"STATUS {result['status']}")
        click.echo(f"Records checked: {result['records_checked']}")
        click.echo(f"Valid links: {result['valid_links']}")
        click.echo(f"Broken links: {result['broken_links']}")
        click.echo(f"Cross-case violations: {result['cross_case_violations']}")
        click.echo(f"Warnings: {result['warning_count']}")
        for warning in result["warnings"][:25]:
            click.echo(f"{warning['status'].upper()} {warning['record']}: {warning['message']}")
        if result["status"] != "PASS":
            raise click.ClickException("Traceability validation found invalid provenance links.")

    @app.cli.command("prepare-final-demo")
    def prepare_final_demo_command():
        """Idempotently prepare synthetic inputs; never run investigation analysis."""
        try:
            result = prepare_final_demo()
        except (RuntimeError, ValueError, OSError) as error:
            raise click.ClickException(str(error)) from error
        click.echo(
            f"Synthetic final demo prepared: case={result['case'].case_number}; "
            f"evidence_created={result['evidence_created']}; investigation_executed=no."
        )
        if result["hospital"]:
            click.echo(f"Digital Twin ready: {result['hospital'].twin_reference}.")
        if result["edge_device"]:
            click.echo(f"Virtual Edge ready: {result['edge_device'].edge_reference}.")
        if result["edge_token"]:
            click.echo("ONE-TIME VIRTUAL EDGE TOKEN — copy securely; it will not be displayed again:")
            click.echo(result["edge_token"])
        click.echo("No finding, claim result, report, real API call, hardware action, or external connection was created.")

    @app.cli.command("demo-readiness")
    def demo_readiness_command():
        """Report actual demo prerequisites without running an investigation."""
        result = demo_readiness()
        for check in result["checks"]:
            click.echo(f"{check['status'].upper()} {check['label']}: {check['detail']}")
        if not result["ready"]:
            raise click.ClickException("One or more required demo prerequisites are not ready.")

    @app.cli.command("reset-final-demo")
    @click.option(
        "--confirm",
        type=click.Choice(["RESET-SYNTHETIC-DEMO"], case_sensitive=True),
        required=True,
        help="Required exact confirmation phrase.",
    )
    def reset_final_demo_command(confirm):
        """Reset disposable Phase 16 demo preparation while preserving evidence."""
        try:
            result = reset_final_demo()
        except (RuntimeError, ValueError, OSError) as error:
            raise click.ClickException(str(error)) from error
        click.echo(f"Demo reset: {result['action']}.")
        click.echo("The reserved Meridian case, evidence bytes, derived history, and normal cases were preserved.")

    @app.cli.command("final-system-check")
    def final_system_check_command():
        """Run secret-free release-candidate checks."""
        checks = final_system_checks()
        for check in checks:
            click.echo(f"{check['status']} {check['name']}: {check['detail']}")
        if any(check["status"] == "FAIL" for check in checks):
            raise click.ClickException("One or more final system checks failed.")
