"""Phase 12 v1.0 integration, demo, dashboard, and release tests."""

import json

from app.cases.services import create_case
from app.demo import DEMO_TITLE, setup_demo
from app.extensions import db
from app.models import (
    Case,
    CaseAssignment,
    Claim,
    Evidence,
    ForensicFinding,
    ReportGenerationRun,
    User,
    VerificationRun,
)
from app.reports.services import run_dir
from app.version import APP_VERSION


def test_release_version_is_visible_in_safe_outputs(client):
    health = client.get("/health").get_json()
    assert health == {
        "application": "MedForensics AI",
        "status": "ok",
        "version": APP_VERSION,
    }
    assert f"v{APP_VERSION}".encode() in client.get("/about").data
    assert f"v{APP_VERSION}".encode() in client.get("/admin/readiness").data


def test_dashboard_and_case_list_are_authorization_scoped(app):
    with app.app_context():
        investigator = User(
            username="scoped-investigator",
            display_name="Scoped Investigator",
            role="Investigator",
            is_active=True,
        )
        investigator.set_password("Silver Harbor 72! Compass")
        db.session.add(investigator); db.session.flush()
        visible = create_case(
            title="Authorized Synthetic Case", hospital_name="Synthetic Hospital",
            incident_type="Ransomware", status="Open", priority="High",
            investigator_name="Scoped Investigator",
        )
        hidden = create_case(
            title="Hidden Synthetic Case", hospital_name="Synthetic Hospital",
            incident_type="Ransomware", status="Open", priority="Critical",
            investigator_name="Another Investigator",
        )
        db.session.flush()
        db.session.add(CaseAssignment(
            case_id=visible.id, user_id=investigator.id, access_level="Owner", assigned_by_id=1,
        ))
        db.session.commit()

    role_client = app.test_client()
    assert role_client.post("/auth/login", data={
        "username": "scoped-investigator", "password": "Silver Harbor 72! Compass",
    }).status_code == 302
    dashboard = role_client.get("/").get_data(as_text=True)
    listing = role_client.get("/cases").get_data(as_text=True)
    # The approved dashboard exposes aggregate metrics only; record names remain on the
    # authorization-scoped case surface.
    assert "Authorized Synthetic Case" not in dashboard and "Hidden Synthetic Case" not in dashboard
    assert "Authorized Synthetic Case" in listing and "Hidden Synthetic Case" not in listing
    assert "<strong>1</strong><span>Active Cases</span>" in dashboard


def test_case_list_paginates_without_losing_filters(client, app):
    with app.app_context():
        for index in range(26):
            create_case(
                title=f"Pagination Synthetic {index:02d}", hospital_name="Synthetic Hospital",
                incident_type="Other", status="Open", priority="Low",
            )
        db.session.commit()
    first = client.get("/cases?status=Open")
    second = client.get("/cases?status=Open&page=2")
    assert b"Page 1 of 2" in first.data and b"status=Open" in first.data
    assert b"Page 2 of 2" in second.data


def test_complete_demo_is_deterministic_traceable_and_idempotent(app):
    with app.app_context():
        first = setup_demo(complete=True, with_fake_ai=True)
        second = setup_demo(complete=True, with_fake_ai=True)
        case = first["case"]
        assert case.title == DEMO_TITLE
        assert first["evidence_created"] == 7 and second["evidence_created"] == 0
        assert db.session.scalar(db.select(db.func.count(Evidence.id)).where(Evidence.case_id == case.id)) == 7
        assert {finding.rule_id for finding in db.session.scalars(
            db.select(ForensicFinding).where(ForensicFinding.case_id == case.id)
        )} == {"AUTH-001", "AUTH-002", "EHR-001", "RANSOM-001", "DEVICE-001", "NETWORK-001", "SYSTEM-001"}
        results = set(db.session.scalars(
            db.select(VerificationRun.system_result).where(VerificationRun.case_id == case.id)
        ))
        assert results == {"Supported", "Partially Supported", "Contradicted", "Insufficient Evidence", "Unable to Determine"}
        assert db.session.scalar(db.select(db.func.count(Claim.id)).where(Claim.case_id == case.id)) == 5
        assert first["complete"]["report"] == second["complete"]["report"]
        report = db.session.scalar(db.select(ReportGenerationRun).where(
            ReportGenerationRun.run_reference == first["complete"]["report"]
        ))
        assert report.pdf_integrity_status == "Verified"
        exported = json.loads((run_dir(report) / "report.json").read_text(encoding="utf-8"))
        manifest = json.loads((run_dir(report) / "evidence_manifest.json").read_text(encoding="utf-8"))
        assert exported["report"]["application_version"] == APP_VERSION
        assert manifest["application_version"] == APP_VERSION
        assert "stored_filename" not in json.dumps(exported) + json.dumps(manifest)


def test_demo_case_page_reports_real_completed_progress(client, app):
    with app.app_context():
        result = setup_demo(complete=True)
        case_id = result["case"].id
    page = client.get(f"/cases/{case_id}").get_data(as_text=True)
    for label in (
        "Case progress", "Integrity verified", "Evidence parsed", "Timeline built",
        "Detection completed", "Claims reviewed", "Report generated",
    ):
        assert label in page
    assert "Phase boundary" not in page


def test_valid_report_form_post_uses_case_information_field(client, app):
    with app.app_context():
        case = create_case(
            title="Valid Report Form Synthetic Case", hospital_name="Synthetic Hospital",
            incident_type="Other", status="Open", priority="Medium",
        )
        db.session.commit(); case_id = case.id
    response = client.post(f"/cases/{case_id}/reports/new", data={
        "report_title": "Valid Form Report",
        "report_type": "Full Forensic Investigation Report",
        "purpose": "Synthetic form regression validation",
        "prepared_for": "Test",
        "prepared_by": "Test Investigator",
        "organization_name": "MedForensics AI",
        "include_case_information": "y",
    })
    assert response.status_code == 302
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(ReportGenerationRun.id)).where(
            ReportGenerationRun.case_id == case_id
        )) == 1


def test_demo_command_refuses_production_mode(app):
    with app.app_context():
        app.config["ENVIRONMENT_NAME"] = "production"
        runner = app.test_cli_runner()
        result = runner.invoke(args=["setup-demo"])
        assert result.exit_code != 0
        assert "restricted to development or testing" in result.output
