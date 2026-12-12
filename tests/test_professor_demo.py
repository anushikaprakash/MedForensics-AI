"""Focused safety checks for the read-only professor shortcut page."""

from app.extensions import db
from app.models import User


def test_professor_demo_is_visible_to_administrator_and_has_all_shortcuts(client):
    response = client.get("/professor-demo")
    assert response.status_code == 200
    for label in (
        b"OPEN DEMO CASE", b"SHOW EVIDENCE INTEGRITY", b"SHOW TIMELINE",
        b"SHOW THREAT DETECTION", b"SHOW MFAI ANALYSIS", b"SHOW TRAINING HISTORY",
        b"SHOW FORENSIC TOOL RESULT", b"SHOW FINAL REPORT", b"OPEN MERIDIAN",
    ):
        assert label in response.data


def test_professor_demo_is_administrator_only(app):
    with app.app_context():
        user = User(username="demo-viewer", display_name="Demo Viewer", role="Investigator", is_active=True)
        user.set_password("Synthetic Viewer 73! Harbor")
        db.session.add(user)
        db.session.commit()
    other = app.test_client()
    assert other.post("/auth/login", data={"username": "demo-viewer", "password": "Synthetic Viewer 73! Harbor"}).status_code == 302
    assert other.get("/professor-demo").status_code == 403
