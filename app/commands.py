"""Flask CLI commands for local database setup and synthetic demo data."""

import click
import json
import secrets
from flask import Flask, current_app

from .cases.services import create_case
from .extensions import db
from .models import Case, CaseAssignment, User

SYNTHETIC_CLAIMS = (
    ("The account nurse_04 experienced repeated failed login attempts.", "Authentication"),
    ("The account nurse_04 successfully logged in from 192.168.10.45 after the failed attempts.", "Authentication"),
    ("EHR access occurred after the suspicious authentication activity.", "Data Access"),
    ("The medical device configuration was changed during the incident.", "Medical Device"),
    ("The hospital server became unavailable after suspicious file activity.", "System Availability"),
    ("A specific person intentionally caused the incident.", "Incident Attribution"),
)


DEMO_CASES = (
    {
        "title": "Meridian Care Hospital Ransomware Incident",
        "hospital_name": "Meridian Care Hospital (Synthetic)",
        "incident_type": "Ransomware",
        "description": "Synthetic ransomware investigation scenario for development testing.",
        "status": "Open",
        "priority": "Critical",
        "investigator_name": "Demo Investigator",
    },
    {
        "title": "Unauthorized EHR Access Investigation",
        "hospital_name": "Northstar Health Centre (Synthetic)",
        "incident_type": "Unauthorized Access",
        "description": "Synthetic access-review scenario with no patient information.",
        "status": "Under Investigation",
        "priority": "High",
        "investigator_name": "Demo Investigator",
    },
    {
        "title": "Infusion Pump Configuration Tampering",
        "hospital_name": "Lakeside Teaching Hospital (Synthetic)",
        "incident_type": "Medical Device Tampering",
        "description": "Synthetic medical-device configuration scenario for development testing.",
        "status": "On Hold",
        "priority": "High",
        "investigator_name": "Demo Investigator",
    },
)


def register_commands(app: Flask, *, identity_only: bool = False) -> None:
    """Register database setup commands on an application instance."""

    @app.cli.command("init-db")
    def init_db_command() -> None:
        """Create local database tables without replacing migration support."""
        db.create_all()
        click.echo("Database tables created.")

    @app.cli.command("create-admin")
    @click.option("--username", prompt=True)
    @click.option("--display-name", prompt=True)
    @click.option("--email", default="", prompt=False)
    @click.password_option(confirmation_prompt=True)
    def create_admin_command(username: str, display_name: str, email: str, password: str) -> None:
        """Create an initial administrator without exposing a web registration route."""
        from .admin.services import AdminServiceError
        from .auth.validators import normalize_username, validate_password
        try:
            normalized = normalize_username(username)
            normalized_email = email.strip().lower() or None
            validate_password(password, username=normalized, email=normalized_email or "")
            if db.session.scalar(db.select(User).where(User.username == normalized)):
                raise AdminServiceError("That username is already in use.")
            if normalized_email and db.session.scalar(db.select(User).where(User.email == normalized_email)):
                raise AdminServiceError("That email address is already in use.")
            user = User(
                username=normalized, display_name=" ".join(display_name.split()), email=normalized_email,
                role="Administrator", is_active=True, must_change_password=False,
            )
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
        except (ValueError, AdminServiceError) as exc:
            db.session.rollback()
            raise click.ClickException(str(exc)) from exc
        from .security.audit import record_event
        record_event(
            "Initial administrator created", "Administration", target_type="User",
            target_id=user.id, target_reference=user.username,
        )
        click.echo(f"Administrator {user.username} created.")

    @app.cli.command("bootstrap-production-admin")
    def bootstrap_production_admin_command() -> None:
        """Create the first production administrator from secret environment values."""
        import os
        if current_app.config.get("ENVIRONMENT_NAME") != "production":
            raise click.ClickException("Production administrator bootstrap is available only in production.")
        existing = db.session.scalar(
            db.select(User).where(User.role == "Administrator", User.is_active.is_(True)).order_by(User.id)
        )
        if existing is not None:
            click.echo("An active production Administrator already exists; bootstrap made no change.")
            return
        from .auth.validators import normalize_username, validate_password
        username = normalize_username(os.environ.get("INITIAL_ADMIN_USERNAME", ""))
        display_name = " ".join(os.environ.get("INITIAL_ADMIN_DISPLAY_NAME", "").split())
        password = os.environ.get("INITIAL_ADMIN_PASSWORD", "")
        if not display_name:
            raise click.ClickException("INITIAL_ADMIN_DISPLAY_NAME is required for first deployment.")
        validate_password(password, username=username, email="")
        user = User(
            username=username, display_name=display_name, email=None,
            role="Administrator", is_active=True, must_change_password=True,
        )
        user.set_password(password)
        db.session.add(user); db.session.commit()
        from .security.audit import record_event
        record_event(
            "Initial production administrator created", "Administration",
            target_type="User", target_id=user.id, target_reference=user.username,
        )
        click.echo(f"Production Administrator {user.username} created; password was not printed.")

    if identity_only:
        return

    @app.cli.command("create-forensic-worker")
    @click.option("--name", prompt="Worker display name")
    @click.option("--created-by", prompt="Active administrator username")
    @click.option(
        "--tools", default="autopsy,volatility3,tshark,yara,exiftool", show_default=True,
        help="Comma-separated allowlist; Wireshark and arbitrary commands are never permitted.",
    )
    def create_forensic_worker_command(name: str, created_by: str, tools: str) -> None:
        """Issue one revocable workstation token and print it exactly once."""
        from .forensic_tools.constants import TOOL_IDS
        from .forensic_worker.authentication import issue_token
        from .forensic_worker.services import WORKER_TOOLS
        from .models import ForensicWorker
        if len(current_app.config.get("WORKER_TOKEN_PEPPER", "")) < 32:
            raise click.ClickException("Set a WORKER_TOKEN_PEPPER of at least 32 characters first.")
        allowed = sorted({item.strip() for item in tools.split(",") if item.strip()})
        if not allowed or not set(allowed) <= WORKER_TOOLS or "wireshark" in allowed or not set(allowed) <= set(TOOL_IDS):
            raise click.ClickException("The worker tool allowlist is invalid.")
        administrator = db.session.scalar(
            db.select(User).where(
                User.username == created_by.strip().lower(), User.role == "Administrator", User.is_active.is_(True)
            )
        )
        if administrator is None:
            raise click.ClickException("Worker registration requires an existing active administrator.")
        worker = ForensicWorker(
            worker_reference=secrets.token_hex(6), display_name=" ".join(name.split())[:120],
            token_digest="pending", allowed_tools_json=json.dumps(allowed), created_by=administrator,
        )
        db.session.add(worker)
        token = issue_token(worker)
        db.session.commit()
        click.echo(f"Worker {worker.worker_reference} created for: {', '.join(allowed)}")
        click.echo("Store this bearer token now; it cannot be recovered:")
        click.echo(token)

    @app.cli.command("revoke-forensic-worker")
    @click.option("--reference", required=True)
    def revoke_forensic_worker_command(reference: str) -> None:
        """Revoke a workstation credential and prevent new claims/results."""
        from .models import ForensicWorker, utc_now
        worker = db.session.scalar(db.select(ForensicWorker).where(ForensicWorker.worker_reference == reference))
        if worker is None:
            raise click.ClickException("No forensic worker has that reference.")
        worker.is_active = False
        worker.revoked_at = utc_now()
        db.session.commit()
        click.echo(f"Worker {worker.worker_reference} revoked.")

    @app.cli.command("reset-admin-password")
    @click.option("--username", prompt=True)
    @click.password_option(confirmation_prompt=True)
    def reset_admin_password_command(username: str, password: str) -> None:
        """Reset an existing development administrator without exposing its password."""
        if current_app.config.get("ENVIRONMENT_NAME") != "development":
            raise click.ClickException(
                "Administrator recovery is available only in the development environment."
            )

        from .admin.services import reset_password
        from .auth.validators import normalize_username
        from .security.audit import record_event

        try:
            normalized = normalize_username(username)
            user = db.session.scalar(
                db.select(User).where(
                    User.username == normalized,
                    User.role == "Administrator",
                )
            )
            if user is None:
                raise click.ClickException(
                    "No administrator with that username exists. Use create-admin first."
                )
            if not user.is_active:
                raise click.ClickException(
                    "That administrator is inactive and cannot be recovered by a password reset."
                )
            reset_password(user, password, require_change=False)
        except ValueError as exc:
            db.session.rollback()
            raise click.ClickException(str(exc)) from exc

        record_event(
            "Development administrator password reset",
            "Administration",
            target_type="User",
            target_id=user.id,
            target_reference=user.username,
        )
        click.echo(
            f"Administrator {user.username} password reset; lockout cleared and old sessions invalidated."
        )

    @app.cli.command("create-backup")
    def create_backup_command() -> None:
        """Create a consistent SQLite backup and SHA-256 manifest."""
        from .backup.services import create_backup
        from .security.audit import record_event
        try:
            manifest = create_backup(created_by="Local CLI operator")
        except (RuntimeError, OSError) as exc:
            raise click.ClickException(str(exc)) from exc
        record_event("Backup created", "Backup", target_type="Backup", target_reference=manifest["backup_reference"])
        click.echo(f"Created and hashed {manifest['backup_reference']} ({manifest['size_bytes']} bytes) in {current_app.config['BACKUP_FOLDER']}.")

    @app.cli.command("verify-backup")
    @click.option("--reference", "reference_option")
    @click.argument("reference_arg", required=False)
    def verify_backup_command(reference_option: str | None, reference_arg: str | None) -> None:
        """Verify a backup manifest, size, hash, and SQLite integrity."""
        from .backup.services import verify_backup
        from .security.audit import record_event
        reference = reference_option or reference_arg
        if not reference:
            raise click.ClickException("Provide --reference BK-YYYY-NNNN.")
        try:
            result = verify_backup(reference)
        except ValueError as exc:
            raise click.ClickException(str(exc)) from exc
        record_event(
            "Backup verified", "Backup", result["status"],
            target_type="Backup", target_reference=result["backup_reference"],
            details={"status": result["status"]},
        )
        click.echo(f"{result['backup_reference']}: {result['status']} — {result['message']}")
        if result["status"] != "Verified":
            raise click.ClickException("Backup verification did not pass.")

    @app.cli.command("security-check")
    def security_check_command() -> None:
        """Check deployment-critical configuration without printing secret values."""
        from pathlib import Path
        checks = {
            "debug_disabled": not current_app.debug,
            "secret_present": bool(current_app.config.get("SECRET_KEY")),
            "csrf_enabled": bool(current_app.config.get("WTF_CSRF_ENABLED")),
            "database_configured": bool(current_app.config.get("SQLALCHEMY_DATABASE_URI")),
            "upload_storage": Path(current_app.config["UPLOAD_FOLDER"]).is_dir(),
            "report_storage": Path(current_app.config["REPORT_FOLDER"]).is_dir(),
            "backup_storage": Path(current_app.config["BACKUP_FOLDER"]).is_dir(),
            "ai_configuration": not current_app.config.get("AI_ENABLED") or bool(current_app.config.get("OPENAI_API_KEY") and current_app.config.get("OPENAI_MODEL")),
        }
        for name, passed in checks.items():
            click.echo(f"{'PASS' if passed else 'FAIL'} {name}")
        if not all(checks.values()):
            raise click.ClickException("One or more security checks failed.")

    @app.cli.command("seed-demo")
    def seed_demo_command() -> None:
        """Create the three synthetic demo cases if their titles are absent."""
        created = 0
        try:
            for case_data in DEMO_CASES:
                exists = db.session.scalar(
                    db.select(Case).where(Case.title == case_data["title"])
                )
                if exists is None:
                    create_case(**case_data)
                    created += 1
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        click.echo(f"Synthetic demo seed complete: {created} case(s) created.")

    @app.cli.command("seed-claims")
    @click.option("--case-id", type=int, required=True)
    def seed_claims_command(case_id: int) -> None:
        """Create idempotent synthetic Phase 9 claims for one case."""
        from .claims.services import create_claim
        from .models import Claim
        case = db.session.get(Case, case_id)
        if case is None:
            raise click.ClickException("The selected case does not exist.")
        created = 0
        for claim_text, claim_type in SYNTHETIC_CLAIMS:
            exists = db.session.scalar(db.select(Claim).where(Claim.case_id == case.id, Claim.normalized_claim_text == claim_text.lower()))
            if exists is None:
                create_claim(case, claim_text, claim_type, case.investigator_name or "Demo Investigator", "Synthetic Phase 9 seed")
                created += 1
        click.echo(f"Synthetic claim seed complete: {created} claim(s) created for {case.case_number}.")

    @app.cli.command("generate-demo-report")
    @click.option("--case-id",type=int,required=True)
    def generate_demo_report(case_id):
        from .models import ReportGenerationRun
        from .reports.services import create_configuration,generate_report
        case=db.session.get(Case,case_id)
        if not case:raise click.ClickException("The selected case does not exist.")
        existing=db.session.scalar(db.select(ReportGenerationRun).where(ReportGenerationRun.case_id==case.id,ReportGenerationRun.report_title=="Meridian Care Hospital Synthetic Ransomware Investigation",ReportGenerationRun.status.in_(("Completed","Completed With Warnings"))))
        if existing:click.echo(f"Demo report already exists: {existing.run_reference}");return
        data={"report_title":"Meridian Care Hospital Synthetic Ransomware Investigation","report_type":"Full Forensic Investigation Report","purpose":"Demonstration of evidence-grounded healthcare digital forensic reporting using synthetic data.","prepared_for":"Academic Project Demonstration","prepared_by":"Project Investigator","organization_name":"MedForensics AI"}
        run=generate_report(case,create_configuration(case,data));click.echo(f"Generated {run.run_reference} version {run.report_version}.")

    @app.cli.command("setup-demo")
    @click.option("--investigator-username", default="", help="Assign the demo case to an existing investigator.")
    @click.option("--create-investigator", is_flag=True, help="Explicitly create the named synthetic investigator if absent.")
    @click.option("--investigator-display-name", default="Demo Investigator", show_default=True)
    @click.option("--complete", is_flag=True, help="Also run parsing, timeline, detection, claim review, and reporting.")
    @click.option("--with-fake-ai", is_flag=True, help="Use the deterministic fake AI provider; requires --complete.")
    def setup_demo_command(investigator_username, create_investigator, investigator_display_name, complete, with_fake_ai):
        """Create the guarded, synthetic Meridian Care Hospital v1 demonstration."""
        from .auth.validators import normalize_username, validate_password
        from .demo import setup_demo

        investigator = None
        if create_investigator and not investigator_username:
            raise click.ClickException("--create-investigator requires --investigator-username.")
        if investigator_username:
            normalized = normalize_username(investigator_username)
            investigator = db.session.scalar(db.select(User).where(User.username == normalized))
            if investigator is None and create_investigator:
                password = click.prompt("Investigator password", hide_input=True, confirmation_prompt=True)
                try:
                    validate_password(password, username=normalized)
                except ValueError as exc:
                    raise click.ClickException(str(exc)) from exc
                investigator = User(
                    username=normalized,
                    display_name=" ".join(investigator_display_name.split()),
                    role="Investigator",
                    is_active=True,
                    must_change_password=False,
                )
                investigator.set_password(password)
                db.session.add(investigator)
                db.session.commit()
                click.echo(f"Created synthetic investigator account {investigator.username}.")
            elif investigator is None:
                raise click.ClickException("The requested investigator does not exist. Use --create-investigator explicitly or create it through administration.")
            elif investigator.role not in {"Investigator", "Administrator"}:
                raise click.ClickException("The requested account is not an Investigator or Administrator.")

        try:
            result = setup_demo(investigator, complete=complete, with_fake_ai=with_fake_ai)
        except (RuntimeError, OSError, ValueError) as exc:
            db.session.rollback()
            raise click.ClickException(str(exc)) from exc

        case = result["case"]
        click.echo(
            f"Synthetic demo ready: {case.case_number}; "
            f"case created={result['case_created']}; evidence created={result['evidence_created']}; "
            f"assignment created={result['assigned']}."
        )
        if result["complete"]:
            completed = result["complete"]
            outcomes = ", ".join(f"{key}={value}" for key, value in sorted(completed["claim_results"].items()))
            click.echo(
                f"Derived workflow ready: timeline={completed['timeline']}; detection={completed['detection']}; "
                f"findings={completed['findings']}; claims=[{outcomes}]; report={completed['report']}."
            )
        else:
            click.echo("Raw evidence is ready. Sign in and perform integrity verification, parsing, timeline, detection, claims, and reporting manually.")
