"""Targeted regression coverage for the final two release defects."""

from pathlib import Path

from app.monitoring.providers import CollectorError, MeridianCollector


SEARCH_MARKER = b'id="global-search"'


def test_primary_pages_share_the_global_search(client):
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert SEARCH_MARKER in dashboard.data

    for route in (
        "/investigations/start",
        "/cases-and-incidents",
        "/investigations/current?tab=ai",
        "/forensic-tools",
        "/investigations/current?tab=report",
    ):
        response = client.get(route, follow_redirects=True)
        assert response.status_code == 200, route
        assert SEARCH_MARKER in response.data, route


def test_start_investigation_loads_external_connector_script_without_inline_script(client):
    response = client.get("/investigations/start")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'src="/static/js/connected-start.js?v=20261013-1"' in html
    assert "async function checkMeridian" not in html
    assert "fetch(panel.dataset.statusUrl" not in html

    script = (Path(__file__).resolve().parents[1] / "app/static/js/connected-start.js").read_text(encoding="utf-8")
    assert "fetch(healthPanel.dataset.statusUrl" in script
    assert 'result.status === "CONNECTED"' in script
    assert 'state.textContent = "OFFLINE' in script


def test_healthy_connector_status_is_connected(client, app, monkeypatch):
    app.config["MERIDIAN_MONITORING_TOKEN"] = "test-token-with-at-least-24-characters"
    monkeypatch.setattr(MeridianCollector, "health", lambda self: {"status": "ok"})
    response = client.get("/investigations/meridian-status")
    assert response.status_code == 200
    assert response.json["status"] == "CONNECTED"


def test_connector_failure_is_truthful_and_not_checking(client, app, monkeypatch):
    app.config["MERIDIAN_MONITORING_TOKEN"] = "test-token-with-at-least-24-characters"

    def unavailable(_self):
        raise CollectorError("Meridian is unavailable", kind="OFFLINE")

    monkeypatch.setattr(MeridianCollector, "health", unavailable)
    response = client.get("/investigations/meridian-status")
    assert response.status_code == 200
    assert response.json["status"] == "OFFLINE"
    assert response.json["service"] == "OFFLINE"
    assert "CHECKING" not in response.get_data(as_text=True)
