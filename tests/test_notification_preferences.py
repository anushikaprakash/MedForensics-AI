from app.extensions import db
from app.models import SecurityAuditLog, User


def test_notification_preferences_are_saved_for_the_authenticated_user(client, app):
    response = client.post(
        "/account/notification-preferences",
        data={
            "notify_evidence_analysis": "y",
            "notify_team_activity": "y",
        },
        headers={"Accept": "application/json"},
    )

    assert response.status_code == 200
    assert response.get_json() == {
        "ok": True,
        "preferences": {
            "notify_case_updates": False,
            "notify_evidence_analysis": True,
            "notify_team_activity": True,
            "notify_system_alerts": False,
        },
    }

    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "test-admin"))
        assert user.notify_case_updates is False
        assert user.notify_evidence_analysis is True
        assert user.notify_team_activity is True
        assert user.notify_system_alerts is False
        audit = db.session.scalar(
            db.select(SecurityAuditLog)
            .where(SecurityAuditLog.action == "Notification preferences updated")
            .order_by(SecurityAuditLog.id.desc())
        )
        assert audit is not None
        assert audit.user_id == user.id


def test_account_renders_operable_switches_and_shared_panel_options(client):
    response = client.get("/account")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert html.count("data-notification-switch") == 4
    assert 'data-notification-preferences' in html
    assert 'disabled' not in html.split('class="notification-list"', 1)[1].split('</div>', 5)[0]
    assert html.count("•••") >= 5
    assert "Admin controls" in html


def test_account_profile_fields_are_editable_and_managed_fields_are_labeled(client):
    response = client.get("/account")
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'name="display_name"' in html
    assert 'name="email"' in html
    assert "Save Profile" in html
    assert "Managed account identifier" in html
    assert "Managed by an administrator" in html


def test_account_profile_update_saves_name_email_and_audit(client, app):
    response = client.post(
        "/account",
        data={"display_name": "Updated Project Administrator", "email": "admin.updated@example.test"},
    )
    assert response.status_code == 302
    assert response.location.endswith("/account")

    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "test-admin"))
        assert user.display_name == "Updated Project Administrator"
        assert user.email == "admin.updated@example.test"
        assert user.username == "test-admin"
        assert user.role == "Administrator"
        audit = db.session.scalar(
            db.select(SecurityAuditLog)
            .where(SecurityAuditLog.action == "Profile settings updated")
            .order_by(SecurityAuditLog.id.desc())
        )
        assert audit is not None and audit.user_id == user.id


def test_account_profile_rejects_invalid_email(client, app):
    response = client.post(
        "/account",
        data={"display_name": "Project Administrator", "email": "not-an-email"},
    )
    assert response.status_code == 200
    assert b"Enter a valid email address" in response.data
    with app.app_context():
        user = db.session.scalar(db.select(User).where(User.username == "test-admin"))
        assert user.email is None


def test_notification_preferences_require_authentication(unauthenticated_client):
    response = unauthenticated_client.post(
        "/account/notification-preferences",
        data={"notify_case_updates": "y"},
        headers={"Accept": "application/json"},
    )

    assert response.status_code in {302, 401}
