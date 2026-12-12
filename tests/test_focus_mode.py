"""Focused checks for the bounded professor-presentation layer."""

from app.extensions import db
from app.models import User


def test_focus_dashboard_has_exactly_five_connected_workflow_entries(client):
    response = client.get("/focus")
    assert response.status_code == 200
    for label in (
        b"Start Investigation", b"Current Investigation", b"AI Analysis",
        b"Forensic Analysis", b"Final Report",
    ):
        assert label in response.data
    assert response.data.count(b'class="focus-card-icon"') == 5
    assert b'href="#"' not in response.data
    assert b"Truthful demonstration boundary" in response.data


def test_legacy_focus_mode_does_not_replace_normal_navigation(client):
    response = client.post("/presentation-mode", data={"mode": "on", "next": "/focus"})
    assert response.status_code == 302 and response.location.endswith("/focus")
    page = client.get("/focus")
    for label in (
        b"Dashboard", b"Start Investigation", b"Cases / Incidents",
        b"AI Analysis", b"Forensic Tools", b"Reports",
    ):
        assert label in page.data
    assert b"Account settings" in page.data
    assert b"Sign out" in page.data
    assert b"Exit Focus Mode" not in page.data

    response = client.post("/presentation-mode", data={"mode": "off", "next": "/focus"})
    assert response.status_code == 302
    assert b"Incident Inbox" in client.get("/focus").data


def test_focus_mode_remains_administrator_only(app):
    with app.app_context():
        user = User(username="focus-viewer", display_name="Focus Viewer", role="Investigator", is_active=True)
        user.set_password("Synthetic Focus 73! Harbor")
        db.session.add(user)
        db.session.commit()
    other = app.test_client()
    assert other.post("/auth/login", data={"username": "focus-viewer", "password": "Synthetic Focus 73! Harbor"}).status_code == 302
    assert other.get("/focus").status_code == 403
    assert other.get("/focus/investigation").status_code == 403

