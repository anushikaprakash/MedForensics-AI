"""Phase 11 authentication, RBAC, audit, backup, and deployment tests."""

import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app import create_app
from app.admin.services import AdminServiceError, remove_assignment, save_assignment, update_user
from app.auth.routes import safe_next_url
from app.auth.validators import password_errors, validate_password
from app.backup.services import create_backup, verify_backup
from app.cases.services import create_case
from app.extensions import db
from app.models import Case, CaseAssignment, Evidence, SecurityAuditLog, User
from app.security.audit import record_event
from app.security.permissions import endpoint_allowed


ROLE_PASSWORD = "Silver Harbor 72! Compass"


def test_csrf_protected_login_post_does_not_raise_server_error(tmp_path):
    """Exercise the real CSRF time-limit path omitted by the shared test fixture."""
    application = create_app({
        "SECRET_KEY": "csrf-integration-test-secret",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'csrf.db').as_posix()}",
        "UPLOAD_FOLDER": str(tmp_path / "uploads"),
        "REPORT_FOLDER": str(tmp_path / "reports"),
        "BACKUP_FOLDER": str(tmp_path / "backups"),
        "WTF_CSRF_ENABLED": True,
        "RATELIMIT_ENABLED": False,
    })
    with application.app_context():
        db.create_all()
    client = application.test_client()
    page = client.get("/login")
    token = re.search(rb'name="csrf_token"[^>]*value="([^"]+)"', page.data).group(1).decode()
    response = client.post("/login", data={
        "csrf_token": token,
        "username": "nonexistent-user",
        "password": "definitely-wrong-password",
    })
    assert response.status_code == 200
    assert b"Sign-in failed" in response.data


def make_user(app, username, role, *, active=True):
    with app.app_context():
        user = User(username=username, display_name=username.title(), role=role, is_active=active)
        user.set_password(ROLE_PASSWORD)
        db.session.add(user)
        db.session.commit()
        return user.id


def login_as(app, username):
    client = app.test_client()
    password = "Harbor Quartz 47! Beacon" if username == "test-admin" else ROLE_PASSWORD
    response = client.post("/auth/login", data={"username": username, "password": password})
    assert response.status_code == 302
    return client


def make_case(app, user_id=None, level="Viewer"):
    with app.app_context():
        case = create_case(
            title=f"Synthetic security case {time.time_ns()}",
            hospital_name="Synthetic Test Hospital",
            incident_type="Unauthorized Access",
            description="Synthetic Phase 11 authorization test.",
            status="Open",
            priority="High",
            investigator_name="Test Investigator",
        )
        db.session.flush()
        if user_id:
            db.session.add(CaseAssignment(case_id=case.id, user_id=user_id, access_level=level, assigned_by_id=1))
        db.session.commit()
        return case.id


def case_form(title="Phase 11 synthetic case"):
    return {
        "title": title,
        "hospital_name": "Synthetic Test Hospital",
        "incident_type": "Unauthorized Access",
        "description": "Synthetic only.",
        "status": "Open",
        "priority": "High",
        "investigator_name": "Test Investigator",
    }


def test_health_remains_public(unauthenticated_client):
    assert unauthenticated_client.get("/health").status_code == 200


def test_application_home_requires_authentication(unauthenticated_client):
    response = unauthenticated_client.get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_login_page_has_no_registration_link(unauthenticated_client):
    response = unauthenticated_client.get("/auth/login")
    assert response.status_code == 200
    assert b"No self-registration" in response.data
    assert b"Register" not in response.data


def test_root_login_and_account_routes_are_available(app, unauthenticated_client):
    assert unauthenticated_client.get("/login").status_code == 200
    role_client = login_as(app, "test-admin")
    assert role_client.get("/account").status_code == 200
    assert role_client.get("/account/change-password").status_code == 200


def test_valid_login_establishes_authenticated_session(app):
    response = login_as(app, "test-admin").get("/")
    assert response.status_code == 200


def test_invalid_login_message_is_generic(unauthenticated_client):
    response = unauthenticated_client.post("/auth/login", data={"username": "missing", "password": "wrong"})
    assert b"Sign-in failed" in response.data
    assert b"does not exist" not in response.data


def test_login_lockout_after_five_failures(app):
    user_id = make_user(app, "lock-test", "Investigator")
    client = app.test_client()
    for _ in range(5):
        client.post("/auth/login", data={"username": "lock-test", "password": "incorrect"})
    with app.app_context():
        user = db.session.get(User, user_id)
        assert user.failed_login_attempts == 5
        assert user.is_locked


def test_inactive_account_cannot_sign_in(app):
    make_user(app, "inactive-user", "Reviewer", active=False)
    response = app.test_client().post("/auth/login", data={"username": "inactive-user", "password": ROLE_PASSWORD})
    assert response.status_code == 200
    assert b"Sign-in failed" in response.data


@pytest.mark.parametrize("value", ["https://evil.example", "//evil.example/path", "javascript:alert(1)", "\\evil"])
def test_external_next_urls_are_rejected(value):
    assert safe_next_url(value) is None


def test_local_next_url_is_accepted():
    assert safe_next_url("/cases?status=Open") == "/cases?status=Open"


def test_external_next_is_not_used_after_login(app):
    response = app.test_client().post(
        "/auth/login?next=https://evil.example", data={"username": "test-admin", "password": "Harbor Quartz 47! Beacon"}
    )
    assert "evil.example" not in response.headers["Location"]


def test_logout_is_post_only(client):
    assert client.get("/auth/logout").status_code == 405
    assert client.post("/auth/logout").status_code == 302


def test_password_is_stored_as_scrypt_hash(app):
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "test-admin"))
        assert user.password_hash.startswith("scrypt:")
        assert "Harbor Quartz 47! Beacon" not in user.password_hash


@pytest.mark.parametrize(
    "password,username,error_fragment",
    [
        ("Short7!", "someone", "at least 12"),
        ("password123!", "someone", "commonly used"),
        ("CaseUser-Long-Password!9", "caseuser", "username"),
    ],
)
def test_password_policy_rejects_unsafe_values(password, username, error_fragment):
    assert any(error_fragment in error for error in password_errors(password, username=username))


def test_password_policy_accepts_strong_passphrase():
    validate_password("Quartz Meadow 84! Lantern", username="analyst")


def test_unassigned_investigator_cannot_list_or_open_case(app):
    user_id = make_user(app, "unassigned-investigator", "Investigator")
    case_id = make_case(app)
    role_client = login_as(app, "unassigned-investigator")
    assert f"/cases/{case_id}" not in role_client.get("/cases").get_data(as_text=True)
    assert role_client.get(f"/cases/{case_id}").status_code == 404


def test_indirect_evidence_id_cannot_bypass_case_assignment(app):
    user_id = make_user(app, "indirect-id-user", "Investigator")
    make_case(app, user_id, "Viewer")
    protected_case_id = make_case(app)
    with app.app_context():
        evidence = Evidence(
            evidence_number="EV-2026-9999", case_id=protected_case_id,
            original_filename="synthetic.log", stored_filename="synthetic-idor.log",
            file_extension=".log", mime_type="text/plain", file_size=10,
            sha256_hash="0" * 64, evidence_type="Authentication Log",
            source_system="Synthetic Source", uploaded_by="Synthetic Test",
        )
        db.session.add(evidence)
        db.session.commit()
        evidence_id = evidence.id
    assert login_as(app, "indirect-id-user").get(f"/evidence/{evidence_id}").status_code == 404


def test_role_permission_matrix_for_analysis_review_and_audit(app):
    investigator_id = make_user(app, "matrix-investigator", "Investigator")
    reviewer_id = make_user(app, "matrix-reviewer", "Reviewer")
    auditor_id = make_user(app, "matrix-auditor", "Auditor")
    case_id = make_case(app, investigator_id, "Owner")
    with app.app_context():
        db.session.add_all([
            CaseAssignment(case_id=case_id, user_id=reviewer_id, access_level="Reviewer", assigned_by_id=1),
            CaseAssignment(case_id=case_id, user_id=auditor_id, access_level="Viewer", assigned_by_id=1),
        ])
        db.session.commit()
        investigator = db.session.get(User, investigator_id)
        reviewer = db.session.get(User, reviewer_id)
        auditor = db.session.get(User, auditor_id)
        with app.test_request_context(method="POST"):
            for endpoint in (
                "evidence.upload", "events.parse", "timeline.build", "detection.run",
                "claims.verify_claim_route", "ai_assistant.case_brief", "reports.create",
            ):
                assert endpoint_allowed(investigator, endpoint, case_id)
                assert not endpoint_allowed(reviewer, endpoint, case_id)
                assert not endpoint_allowed(auditor, endpoint, case_id)
            assert endpoint_allowed(reviewer, "detection.status", case_id)
            assert endpoint_allowed(reviewer, "claims.review", case_id)


def test_assigned_viewer_can_read_but_cannot_modify_case(app):
    user_id = make_user(app, "case-viewer", "Investigator")
    case_id = make_case(app, user_id, "Viewer")
    role_client = login_as(app, "case-viewer")
    assert role_client.get(f"/cases/{case_id}").status_code == 200
    assert role_client.post(f"/cases/{case_id}/status", data={"status": "Closed"}).status_code == 404


def test_contributor_investigator_can_modify_assigned_case(app):
    user_id = make_user(app, "case-contributor", "Investigator")
    case_id = make_case(app, user_id, "Contributor")
    role_client = login_as(app, "case-contributor")
    assert role_client.post(f"/cases/{case_id}/status", data={"status": "On Hold"}).status_code == 302
    with app.app_context():
        assert db.session.get(Case, case_id).status == "On Hold"


def test_reviewer_can_read_assigned_case_but_not_general_write(app):
    user_id = make_user(app, "assigned-reviewer", "Reviewer")
    case_id = make_case(app, user_id, "Reviewer")
    role_client = login_as(app, "assigned-reviewer")
    assert role_client.get(f"/cases/{case_id}").status_code == 200
    assert role_client.post(f"/cases/{case_id}/status", data={"status": "Closed"}).status_code == 404


def test_auditor_requires_case_assignment_for_case_data(app):
    user_id = make_user(app, "case-auditor", "Auditor")
    unassigned_case = make_case(app)
    assigned_case = make_case(app, user_id, "Viewer")
    role_client = login_as(app, "case-auditor")
    assert role_client.get(f"/cases/{unassigned_case}").status_code == 404
    assert role_client.get(f"/cases/{assigned_case}").status_code == 200
    assert role_client.get("/audit").status_code == 200


def test_non_auditor_cannot_access_security_audit(app):
    make_user(app, "plain-investigator", "Investigator")
    assert login_as(app, "plain-investigator").get("/audit").status_code == 403


def test_administrator_can_open_unassigned_case(app, client):
    case_id = make_case(app)
    assert client.get(f"/cases/{case_id}").status_code == 200


def test_case_creation_assigns_creator_as_owner(app, client):
    response = client.post("/cases/new", data=case_form("Creator ownership test"))
    assert response.status_code == 302
    with app.app_context():
        case = db.session.scalar(db.select(Case).where(Case.title == "Creator ownership test"))
        assignment = db.session.scalar(db.select(CaseAssignment).where(CaseAssignment.case_id == case.id))
        assert assignment.access_level == "Owner"
        assert assignment.user.username == "test-admin"


def test_final_active_administrator_cannot_be_deactivated(app):
    with app.app_context():
        admin = db.session.scalar(db.select(User).where(User.username == "test-admin"))
        with pytest.raises(AdminServiceError, match="final active administrator"):
            update_user(admin, {"display_name": admin.display_name, "email": "", "role": "Administrator", "is_active": False}, admin)


def test_administrator_can_deactivate_activate_and_unlock_user(app, client):
    user_id = make_user(app, "managed-user", "Investigator")
    with app.app_context():
        user = db.session.get(User, user_id)
        user.failed_login_attempts = 5
        user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=15)
        db.session.commit()
    assert client.post(f"/admin/users/{user_id}/unlock").status_code == 302
    assert client.post(f"/admin/users/{user_id}/deactivate").status_code == 302
    with app.app_context():
        assert db.session.get(User, user_id).is_active is False
    assert client.post(f"/admin/users/{user_id}/activate").status_code == 302
    with app.app_context():
        user = db.session.get(User, user_id)
        assert user.is_active is True
        assert user.failed_login_attempts == 0
        assert user.locked_until is None


def test_final_case_owner_cannot_be_removed_or_downgraded(app):
    owner_id = make_user(app, "sole-owner", "Investigator")
    case_id = make_case(app, owner_id, "Owner")
    with app.app_context():
        assignment = db.session.scalar(db.select(CaseAssignment).where(CaseAssignment.case_id == case_id))
        with pytest.raises(AdminServiceError, match="final active case owner"):
            remove_assignment(assignment)
        with pytest.raises(AdminServiceError, match="final active case owner"):
            save_assignment(case_id, owner_id, "Viewer", 1)


def test_assignment_removal_route_rejects_mismatched_case_id(app, client):
    owner_id = make_user(app, "route-owner", "Investigator")
    case_id = make_case(app, owner_id, "Owner")
    other_case_id = make_case(app)
    with app.app_context():
        assignment_id = db.session.scalar(db.select(CaseAssignment.id).where(CaseAssignment.case_id == case_id))
    response = client.post(f"/admin/cases/{other_case_id}/assignments/{assignment_id}/remove")
    assert response.status_code == 404


def test_session_timeout_forces_new_login(app, client):
    with client.session_transaction() as session:
        session["last_activity"] = 1.0
    response = client.get("/cases")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_session_version_change_invalidates_existing_session(app, client):
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "test-admin"))
        user.session_version += 1
        db.session.commit()
    assert client.get("/cases").status_code == 302


def test_security_headers_are_present(client):
    response = client.get("/")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    assert response.headers["Cache-Control"] == "no-store"


def test_security_audit_redacts_sensitive_detail_keys(app):
    with app.app_context():
        event = record_event("Redaction test", "Security", details={"password": "secret-value", "safe": "visible"})
        assert "secret-value" not in event.details
        assert "[REDACTED]" in event.details
        assert "visible" in event.details


def test_audit_export_prevents_spreadsheet_formula_injection(app, client):
    with app.app_context():
        record_event("CSV test", "Security", target_reference="=SUM(1,1)")
    response = client.get("/audit/export.csv")
    assert response.status_code == 200
    assert b"'=SUM(1,1)" in response.data


def test_backup_creation_and_verification(app):
    with app.app_context():
        manifest = create_backup()
        result = verify_backup(manifest["backup_reference"])
        assert result["status"] == "Verified"
        assert len(result["sha256"]) == 64


def test_tampered_backup_is_reported_as_mismatch(app):
    with app.app_context():
        manifest = create_backup()
        path = Path(app.config["BACKUP_FOLDER"]) / manifest["database_filename"]
        with path.open("ab") as handle:
            handle.write(b"tamper")
        assert verify_backup(manifest["backup_reference"])["status"] == "Mismatch"


def test_invalid_backup_reference_is_rejected(app):
    with app.app_context(), pytest.raises(ValueError):
        verify_backup("../../outside")


def test_production_configuration_rejects_missing_secret(tmp_path):
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app({
            "ENVIRONMENT_NAME": "production", "SECRET_KEY": None,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(tmp_path / 'prod.db').as_posix()}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"), "REPORT_FOLDER": str(tmp_path / "reports"),
            "BACKUP_FOLDER": str(tmp_path / "backups"),
        })


def test_security_check_cli_detects_test_csrf_override(app):
    result = app.test_cli_runner().invoke(args=["security-check"])
    assert result.exit_code == 1
    assert "FAIL csrf_enabled" in result.output
    assert "PASS debug_disabled" in result.output


def test_create_admin_cli_does_not_echo_password(app):
    result = app.test_cli_runner().invoke(args=[
        "create-admin", "--username", "cli-admin", "--display-name", "CLI Administrator",
        "--password", "Forest Beacon 95! Archive",
    ])
    assert result.exit_code == 0
    assert "Forest Beacon" not in result.output
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "cli-admin"))
        assert user.role == "Administrator"


def test_verify_backup_cli_supports_reference_option(app):
    with app.app_context():
        reference = create_backup()["backup_reference"]
    result = app.test_cli_runner().invoke(args=["verify-backup", "--reference", reference])
    assert result.exit_code == 0
    assert "Verified" in result.output


def test_no_web_registration_endpoint(app):
    assert "auth.register" not in {rule.endpoint for rule in app.url_map.iter_rules()}


def test_audit_log_has_no_web_mutation_routes(app):
    audit_rules = [rule for rule in app.url_map.iter_rules() if rule.rule.startswith("/audit")]
    assert all(rule.methods.issubset({"GET", "HEAD", "OPTIONS"}) for rule in audit_rules)
