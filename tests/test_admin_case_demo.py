"""Focused acceptance coverage for the professor demonstration workflow."""

import sqlite3
from pathlib import Path

from flask_migrate import upgrade

from app import create_app
from app.extensions import db
from app.models import Case, CaseAssignment, User


DEMO_TITLE = "Synthetic Hospital Ransomware Investigation"
DEMO_DESCRIPTION = (
    "Academic synthetic investigation of suspicious activity within the fictional "
    "Meridian Care Hospital environment."
)
INITIAL_PASSWORD = "Initial Harbor 47! Compass"
RESET_PASSWORD = "Recovered Quartz 84! Lantern"


def _application(database_path: Path, storage_root: Path):
    return create_app(
        {
            "TESTING": True,
            "ENVIRONMENT_NAME": "development",
            "SECRET_KEY": "isolated-demo-workflow-test-secret",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path.as_posix()}",
            "UPLOAD_FOLDER": str(storage_root / "uploads"),
            "REPORT_FOLDER": str(storage_root / "reports"),
            "BACKUP_FOLDER": str(storage_root / "backups"),
            "PACKAGE_FOLDER": str(storage_root / "packages"),
            "RESEARCH_DATA_FOLDER": str(storage_root / "research"),
            "WTF_CSRF_ENABLED": False,
            "RATELIMIT_ENABLED": False,
        }
    )


def _case_form(**overrides):
    data = {
        "title": DEMO_TITLE,
        "hospital_name": "Meridian Care Hospital (Synthetic)",
        "incident_type": "Ransomware",
        "description": DEMO_DESCRIPTION,
        "status": "Open",
        "priority": "High",
        "investigator_name": "Project Administrator",
    }
    data.update(overrides)
    return data


def test_admin_login_case_workflow_persists_after_application_restart(tmp_path):
    database_path = tmp_path / "professor-demo.db"
    first_app = _application(database_path, tmp_path / "first-run")

    with first_app.app_context():
        db.create_all()
        admin = User(
            username="demo-admin",
            display_name="Demo Administrator",
            role="Administrator",
            is_active=True,
            failed_login_attempts=5,
        )
        admin.set_password(INITIAL_PASSWORD)
        db.session.add(admin)
        db.session.commit()

    reset = first_app.test_cli_runner().invoke(
        args=[
            "reset-admin-password",
            "--username",
            "demo-admin",
            "--password",
            RESET_PASSWORD,
        ]
    )
    assert reset.exit_code == 0
    assert RESET_PASSWORD not in reset.output

    unauthenticated = first_app.test_client()
    denied = unauthenticated.get("/cases/new")
    assert denied.status_code == 302
    assert "/login" in denied.headers["Location"]

    browser = first_app.test_client()
    login = browser.post(
        "/login",
        data={"username": "demo-admin", "password": RESET_PASSWORD},
    )
    assert login.status_code == 302

    created = browser.post("/cases/new", data=_case_form())
    assert created.status_code == 302
    assert "/cases/" in created.headers["Location"]
    detail_url = created.headers["Location"]

    listing = browser.get("/cases")
    assert listing.status_code == 200
    assert DEMO_TITLE.encode() in listing.data

    detail = browser.get(detail_url)
    assert detail.status_code == 200
    assert DEMO_TITLE.encode() in detail.data
    assert DEMO_DESCRIPTION.encode() in detail.data
    assert browser.get(detail_url).status_code == 200

    with first_app.app_context():
        case = db.session.scalar(db.select(Case).where(Case.title == DEMO_TITLE))
        assert case is not None
        case_id = case.id
        case_number = case.case_number
        assignment = db.session.scalar(
            db.select(CaseAssignment).where(CaseAssignment.case_id == case.id)
        )
        assert assignment is not None
        assert assignment.access_level == "Owner"
        assert assignment.user.username == "demo-admin"
        db.session.remove()
        db.engine.dispose()

    second_app = _application(database_path, tmp_path / "second-run")
    restarted_browser = second_app.test_client()
    restarted_login = restarted_browser.post(
        "/login",
        data={"username": "demo-admin", "password": RESET_PASSWORD},
    )
    assert restarted_login.status_code == 302
    persisted_detail = restarted_browser.get(f"/cases/{case_id}")
    assert persisted_detail.status_code == 200
    assert DEMO_TITLE.encode() in persisted_detail.data
    assert case_number.encode() in persisted_detail.data

    with second_app.app_context():
        persisted = db.session.get(Case, case_id)
        assert persisted is not None
        assert persisted.description == DEMO_DESCRIPTION
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


def test_invalid_case_creation_is_not_committed(app, client):
    response = client.post("/cases/new", data=_case_form(title=""))
    assert response.status_code == 200
    assert b"Case title is required." in response.data
    with app.app_context():
        assert db.session.scalar(db.select(Case).where(Case.title == DEMO_TITLE)) is None


def test_reset_admin_password_rejects_non_administrator(app):
    with app.app_context():
        user = User(
            username="ordinary-investigator",
            display_name="Ordinary Investigator",
            role="Investigator",
            is_active=True,
        )
        user.set_password(INITIAL_PASSWORD)
        db.session.add(user)
        db.session.commit()
    app.config["ENVIRONMENT_NAME"] = "development"
    result = app.test_cli_runner().invoke(
        args=[
            "reset-admin-password",
            "--username",
            "ordinary-investigator",
            "--password",
            RESET_PASSWORD,
        ]
    )
    assert result.exit_code != 0
    assert "No administrator with that username exists" in result.output


def test_mfai_schema_upgrade_preserves_existing_report_runs(tmp_path):
    """Regression: adding the MFAI option must not cascade-delete old reports."""
    database_path = tmp_path / "pre-mfai-migration.db"
    connection = sqlite3.connect(database_path)
    connection.execute("PRAGMA foreign_keys=ON")
    connection.executescript(
        """
        CREATE TABLE alembic_version (
            version_num VARCHAR(32) NOT NULL PRIMARY KEY
        );
        INSERT INTO alembic_version(version_num) VALUES ('b16a20260816');
        CREATE TABLE report_configurations (
            id INTEGER NOT NULL PRIMARY KEY
        );
        CREATE TABLE report_generation_runs (
            id INTEGER NOT NULL PRIMARY KEY,
            configuration_id INTEGER NOT NULL,
            FOREIGN KEY(configuration_id) REFERENCES report_configurations(id)
                ON DELETE CASCADE
        );
        INSERT INTO report_configurations(id) VALUES (1);
        INSERT INTO report_generation_runs(id, configuration_id) VALUES (1, 1);
        """
    )
    connection.commit()
    connection.close()

    application = _application(database_path, tmp_path / "migration-storage")
    migrations = Path(__file__).resolve().parents[1] / "migrations"
    with application.app_context():
        # This fixture intentionally models only the report tables, so stop at
        # the report-specific revision rather than applying unrelated later phases.
        upgrade(directory=str(migrations), revision="c15m20260819")
        columns = {
            row[1]
            for row in db.session.execute(
                db.text("PRAGMA table_info(report_configurations)")
            )
        }
        report_count = db.session.execute(
            db.text("SELECT COUNT(*) FROM report_generation_runs")
        ).scalar_one()
        revision = db.session.execute(
            db.text("SELECT version_num FROM alembic_version")
        ).scalar_one()
        assert "include_mfai_assistance" in columns
        assert report_count == 1
        assert revision == "c15m20260819"
        db.session.remove()
        db.engine.dispose()
