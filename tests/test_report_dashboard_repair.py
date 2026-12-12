"""Regression coverage for the final report and dashboard repair."""

import hashlib

from app.extensions import db
from app.models import ConnectedInvestigation


def _limited_investigation(client, app):
    response = client.post("/investigations/start", data={
        "investigation_title": "Limited report regression",
        "application_name": "Authorized Clinical Portal",
        "application_url": "https://clinical.example.test",
        "connection_type": "URL_ONLY_LIMITED",
        "authorization_confirmed": "y",
    })
    assert response.status_code == 302
    with app.app_context():
        row = db.session.scalar(db.select(ConnectedInvestigation))
        return row.id


def test_report_tab_without_existing_report_handles_partial_summary(client, app):
    investigation_id = _limited_investigation(client, app)
    analyzed = client.post(f"/investigations/{investigation_id}/analyze")
    assert analyzed.status_code == 302
    response = client.get(f"/investigations/{investigation_id}?tab=report")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    for expected in (
        "FINAL FORENSIC REPORT", "NOT GENERATED", "Evidence Items", "Timeline Events",
        "MFAI Analyses", "Forensic Tool Results", "Human Review",
        "Generate Complete Forensic PDF Report",
    ):
        assert expected in html


def test_empty_optional_sections_generate_download_and_verify_real_pdf(client, app):
    investigation_id = _limited_investigation(client, app)
    client.post(f"/investigations/{investigation_id}/analyze")
    generated = client.post(f"/investigations/{investigation_id}/report", follow_redirects=True)
    assert generated.status_code == 200
    assert b"Download Report (PDF)" in generated.data
    with app.app_context():
        row = db.session.get(ConnectedInvestigation, investigation_id)
        report_id = row.report_run_id
        stored_hash = row.report_run.pdf_sha256_hash
        assert row.report_run.pdf_integrity_status == "Verified"
    download = client.get(f"/reports/{report_id}/download/pdf")
    assert download.status_code == 200
    assert download.content_type.startswith("application/pdf")
    assert download.data.startswith(b"%PDF") and hashlib.sha256(download.data).hexdigest() == stored_hash
    verified = client.post(f"/investigations/{investigation_id}/report/verify", follow_redirects=True)
    assert verified.status_code == 200 and b"Verified" in verified.data


def test_dashboard_hero_and_investigation_footer_scope(client, app):
    dashboard = client.get("/").get_data(as_text=True)
    assert "images/mono-v4/heart-wireframe.png" in dashboard
    for label in (
        "Active Cases", "Critical Risk", "Evidence Files", "AI Analysis",
        "Investigation Status", "Risk Assessment", "Recent Cases",
    ):
        assert label in dashboard
    for removed_label in ("Case Status", "Incident Timeline", "Recent Alerts", "Recent Evidence"):
        assert removed_label not in dashboard
    investigation_id = _limited_investigation(client, app)
    workspace = client.get(f"/investigations/{investigation_id}").get_data(as_text=True)
    assert "connected-header" in workspace
    css = client.get("/static/css/medforensics-shell-v3.css").get_data(as_text=True)
    assert "mountain-panorama.webp" in css
    assert ".mf-hero" in css
    mono_css = client.get("/static/css/medforensics-mono-v4.css").get_data(as_text=True)
    assert ".command-grid" in mono_css
    assert ".mono-dock" in mono_css
