"""Regression coverage for the monochrome application shell and dynamic case view."""

from app.cases.services import create_case
from app.extensions import db


def test_monochrome_shell_is_shared_by_the_rebuilt_primary_routes(client):
    expected = {
        "/": "MedForensics",
        "/account": "Settings",
        "/investigations/start": "Start Investigation",
        "/forensic-tools": "Forensic Tools",
        "/cases-and-incidents": "Cases &amp; Detected Incidents",
    }
    for route, marker in expected.items():
        response = client.get(route)
        assert response.status_code == 200, route
        html = response.get_data(as_text=True)
        assert "medforensics-mono-v4.css" in html
        assert "mono-shell.js" in html
        assert 'class="mono-dock"' in html
        assert marker in html


def test_generated_monochrome_assets_are_served(client):
    for asset in (
        "clinical-dna-bg.png",
        "heart-wireframe.png",
        "forensic-drive-banner.png",
        "report-hero.png",
        "investigator-avatar.png",
    ):
        response = client.get(f"/static/images/mono-v4/{asset}")
        assert response.status_code == 200, asset
        assert response.content_type == "image/png"


def test_detected_incident_search_and_severity_filters_use_saved_cases(app, client):
    with app.app_context():
        matched = create_case(
            title="Filtered Case Needle",
            hospital_name="Synthetic Test Hospital",
            incident_type="Data Access",
            status="Open",
            priority="Medium",
        )
        control = create_case(
            title="Control Case",
            hospital_name="Synthetic Test Hospital",
            incident_type="Other",
            status="Open",
            priority="High",
        )
        db.session.commit()
        matched_number = matched.case_number
        control_number = control.case_number

    response = client.get("/cases-and-incidents?q=Needle&severity=Medium&state=all")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert matched_number in html
    assert control_number in html
    assert 'value="Needle"' in html
    assert '<option value="Medium" selected>Medium Risk</option>' in html
    assert 'data-case-filter-form' in html
    assert 'data-case-row' in html
    assert 'data-severity="Medium"' in html
    assert 'data-search="' in html
    script = client.get('/static/js/mono-shell.js').get_data(as_text=True)
    assert 'const applyCaseFilters' in script
    assert 'row.hidden = !(matchesText &amp;&amp; matchesSeverity)' not in script
    assert 'row.hidden = !(matchesText && matchesSeverity)' in script
