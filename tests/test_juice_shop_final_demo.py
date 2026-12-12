"""Release regression coverage for the authorized local Juice Shop source."""

from __future__ import annotations

from hashlib import sha256
import json

import pytest

from app.extensions import db
from app.models import ConnectedInvestigation, Evidence, NormalizedEvent, User
from app.services.connectors.juice_shop_connector import (
    CollectionSession,
    JuiceShopConnector,
    JuiceShopConnectorError,
)


def test_application_url_normalization_strips_tracking_and_fragment(app):
    from app.investigation.connected import canonical_url

    with app.app_context():
        assert canonical_url(
            "https://github.com/aligorithm/Zero-Health?utm_source=chatgpt.com#readme"
        ) == "https://github.com/aligorithm/Zero-Health"


def _transaction(status=200, *, preview=None):
    raw = json.dumps(preview or {"ok": True}).encode()
    return {
        "request_id": "request-fixture",
        "timestamp": "2026-10-20T00:00:00Z",
        "response_timestamp": "2026-10-20T00:00:00.100000Z",
        "method": "GET",
        "path": "/",
        "status_code": status,
        "duration_ms": 1.0,
        "content_type": "application/json",
        "request_size": 0,
        "request_body_sha256": None,
        "request_body": None,
        "response_size": len(raw),
        "response_body_sha256": sha256(raw).hexdigest(),
        "response_preview": preview or {"ok": True},
        "raw_response": raw,
    }


def test_connector_is_strictly_restricted_to_authorized_loopback():
    with pytest.raises(JuiceShopConnectorError, match="restricted"):
        JuiceShopConnector("https://example.test")
    with pytest.raises(JuiceShopConnectorError, match="restricted"):
        JuiceShopConnector("http://localhost:3000")


def test_connector_collects_two_real_transaction_sessions_without_forced_labels(monkeypatch):
    connector = JuiceShopConnector()

    def fake_raw(path, *, method="GET", payload=None):
        if path == "/rest/admin/application-version":
            return _transaction(preview={"version": "fixture-version"})
        if path == "/api/SecurityQuestions":
            return _transaction(preview={"data": [{"id": 1}]})
        if path == "/api/Users":
            result = _transaction(status=201, preview={"data": {"id": 7}})
        elif path == "/rest/user/login" and payload and str(payload.get("password", "")).startswith("incorrect-"):
            result = _transaction(status=401, preview={"error": "Invalid email or password."})
        else:
            result = _transaction(status=200)
        result.update({"method": method, "path": path})
        result["request_body"] = payload
        result["request_size"] = len(json.dumps(payload).encode()) if payload else 0
        result["request_body_sha256"] = sha256(json.dumps(payload).encode()).hexdigest() if payload else None
        return result

    monkeypatch.setattr(connector, "_raw_request", fake_raw)
    sessions = connector.collect_activity()
    assert [(item.scenario, len(item.events)) for item in sessions] == [
        ("normal_control", 7), ("suspicious_control", 16)
    ]
    assert [event["status_code"] for event in sessions[1].events[:4]] == [401, 401, 401, 200]
    artifacts = connector.collect_artifacts(sessions)
    assert len(artifacts) == 2
    for artifact in artifacts:
        assert sha256(artifact["content"]).hexdigest() == artifact["sha256"]
        payload = json.loads(artifact["content"])
        assert payload["provenance"]["fabricated_events"] is False
        assert "is_attack" not in artifact["content"].decode()
        assert payload["events"]
        assert all(event["response_body_sha256"] for event in payload["events"])


def test_source_status_reaches_truthful_final_state(client, monkeypatch):
    monkeypatch.setattr(
        JuiceShopConnector,
        "health_check",
        lambda self: {
            "status": "CONNECTED", "service": "ONLINE",
            "authentication": "LOCAL AUTHORIZED SOURCE", "base_url": self.base_url,
            "last_checked": "2026-10-20T00:00:00Z", "message": "ready",
        },
    )
    response = client.get("/investigations/source-status")
    assert response.status_code == 200
    assert response.json["status"] == "CONNECTED"
    assert "CHECKING" not in json.dumps(response.json)


def test_start_page_keeps_source_implementation_out_of_the_frontend(client):
    response = client.get("/investigations/start")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "http://127.0.0.1:3000" in html
    assert "Source Connector Status" not in html
    assert "Juice Shop" not in html
    assert "Evidence Collection" in html
    assert "Authorized local application — connected evidence" in html
    assert "medforensics-mono-v4.css" in html


class _ArtifactCollector:
    provider_id = "owasp_juice_shop_local"

    def health_check(self):
        return {"status": "CONNECTED", "message": "fixture ready"}

    def identify_source(self):
        return {
            "application": "OWASP Juice Shop",
            "description": "Authorized external validation application",
            "base_url": "http://127.0.0.1:3000",
            "version": "fixture-version",
        }

    def collect_activity(self):
        normal = CollectionSession("JS-NORMAL-FIXTURE", "normal_control", "2026-10-20T00:00:00Z")
        suspicious = CollectionSession("JS-SUSPICIOUS-FIXTURE", "suspicious_control", "2026-10-20T00:01:00Z")
        for index, session in enumerate((normal, suspicious)):
            session.events.append({
                "timestamp": f"2026-10-20T00:0{index}:00Z",
                "response_timestamp": f"2026-10-20T00:0{index}:00.100000Z",
                "source_system": "OWASP Juice Shop (Authorized external validation application)",
                "event_category": "Authentication",
                "event_action": "Login Success" if index == 0 else "Login Failed",
                "actor": "authorized-demo-operator", "username": "demo@example.invalid",
                "ip_address": "127.0.0.1", "hostname": "127.0.0.1",
                "severity": "Informational" if index == 0 else "Medium",
                "description": "Actual fixture HTTP response.", "request_id": f"request-{index}",
                "method": "POST", "path": "/rest/user/login", "status_code": 200 if index == 0 else 401,
                "duration_ms": 1.0, "content_type": "application/json", "request_size": 10,
                "request_body_sha256": "a" * 64, "request_body": {"password": "[REDACTED]"},
                "response_size": 10, "response_body_sha256": "b" * 64,
                "response_preview": {"ok": index == 0}, "scenario": session.scenario,
                "session_reference": session.reference,
            })
            session.completed_at = f"2026-10-20T00:0{index}:01Z"
        return [normal, suspicious]

    def build_provenance(self, session):
        return {
            "source": self.identify_source(), "collector": "Fixture collector",
            "collection_method": "Local instrumented HTTP request/response collection",
            "session_reference": session.reference, "scenario": session.scenario,
            "started_at": session.started_at, "completed_at": session.completed_at,
            "event_count": len(session.events), "authorization_scope": "127.0.0.1:3000",
            "fabricated_events": False,
        }

    def collect_artifacts(self, sessions):
        rows = []
        for session in sessions:
            content = json.dumps({
                "schema": "medforensics.juice-shop-http-activity.v1",
                "provenance": self.build_provenance(session), "events": session.events,
            }, sort_keys=True, separators=(",", ":")).encode()
            rows.append({
                "filename": f"{session.reference.lower()}.json", "content": content,
                "sha256": sha256(content).hexdigest(), "session": session,
                "provenance": self.build_provenance(session),
            })
        return rows


def test_real_activity_artifacts_persist_with_verified_hashes(app):
    from app.investigation.connected import _preserve_juice_shop_activity, create_connected_investigation

    with app.app_context():
        actor = db.session.scalar(db.select(User).where(User.username == "test-admin"))
        row = create_connected_investigation({
            "investigation_title": "Juice Shop External Validation",
            "application_name": "OWASP Juice Shop",
            "application_url": "http://127.0.0.1:3000",
            "connection_type": "CONNECTED_APPLICATION",
        }, actor)
        result = _preserve_juice_shop_activity(row, _ArtifactCollector(), actor)
        assert result["raw_event_count"] == 2
        assert len(result["evidence_ids"]) == 2
        evidence = db.session.scalars(db.select(Evidence).where(Evidence.case_id == row.case_id)).all()
        assert all(item.integrity_status == "Verified" and len(item.sha256_hash) == 64 for item in evidence)
        assert all("fabricated_events\": false" in item.provenance.lower() for item in evidence)
        assert db.session.get(ConnectedInvestigation, row.id).application_url == "http://127.0.0.1:3000"


def test_nonlocal_connected_request_safely_becomes_evidence_upload_mode(app):
    from app.investigation.connected import create_connected_investigation

    with app.app_context():
        actor = db.session.scalar(db.select(User).where(User.username == "test-admin"))
        row = create_connected_investigation({
            "investigation_title": "Authorized external repository review",
            "application_name": "External application",
            "application_url": "https://github.com/aligorithm/Zero-Health?utm_source=chatgpt.com",
            "connection_type": "CONNECTED_APPLICATION",
        }, actor)
        assert row.application_url == "https://github.com/aligorithm/Zero-Health"
        assert row.connection_type == "URL_ONLY_LIMITED"
        assert row.connection_status == "LIMITED"


def test_connected_workspace_can_be_created_before_demo_source_is_online(app, monkeypatch):
    from app.investigation import connected as service

    monkeypatch.setattr(
        service,
        "connector_status",
        lambda: {"status": "OFFLINE", "message": "Docker is not running."},
    )
    with app.app_context():
        actor = db.session.scalar(db.select(User).where(User.username == "test-admin"))
        row = service.create_connected_investigation({
            "investigation_title": "Local application investigation",
            "application_name": "Authorized demonstration source",
            "application_url": "http://127.0.0.1:3000",
            "connection_type": "CONNECTED_APPLICATION",
        }, actor)
        assert row.connection_type == "CONNECTED_APPLICATION"
        assert row.connection_status == "NOT_CHECKED"


def test_empty_external_case_is_presented_as_unassessed_and_blocked(client, app):
    response = client.post("/investigations/start", data={
        "investigation_title": "Unassessed external investigation",
        "application_name": "External application",
        "application_url": "https://example.test/path?utm_source=demo",
        "connection_type": "CONNECTED_APPLICATION",
        "authorization_confirmed": "y",
    }, follow_redirects=True)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Risk assessment" in html
    assert "Unassessed" in html
    assert "Awaiting evidence" in html
    assert "Not evaluated" in html
    assert "OPEN REPORT READINESS" in html
    assert "ATTACH EVIDENCE TO ANALYZE" in html
    with app.app_context():
        row = db.session.scalar(db.select(ConnectedInvestigation))
        readiness = client.get(
            f"/investigations/{row.id}?tab=report"
        ).get_data(as_text=True)
    assert "REPORT NOT READY" in readiness
    assert "Preserved evidence" in readiness
    assert "Normalized timeline events" in readiness
    assert "Human investigator review" in readiness
    with app.app_context():
        row = db.session.scalar(db.select(ConnectedInvestigation))
        assert row.case.priority == "Low"
        assert row.analysis_status == "NOT_STARTED"


def test_completed_analysis_routes_human_review_back_to_report(client, app):
    client.post("/investigations/start", data={
        "investigation_title": "Review redirect investigation",
        "application_name": "External application",
        "application_url": "https://example.test/authorized",
        "connection_type": "URL_ONLY_LIMITED",
        "authorization_confirmed": "y",
    })
    with app.app_context():
        row = db.session.scalar(db.select(ConnectedInvestigation))
        evidence = Evidence(
            evidence_number="EV-2026-9999", case_id=row.case_id,
            original_filename="authorized.log", stored_filename="review-flow-authorized.log",
            file_extension="log", mime_type="text/plain", file_size=16,
            sha256_hash="a" * 64, evidence_type="Log File",
            source_system="Authorized test fixture", uploaded_by="test-admin",
            integrity_status="Verified",
        )
        db.session.add(evidence)
        db.session.flush()
        db.session.add(NormalizedEvent(
            event_number="EVT-2026-9999", case_id=row.case_id, evidence_id=evidence.id,
            source_type="log", source_system="Authorized test fixture",
            event_category="Other", event_action="Observed activity",
            severity="Low", description="Source-linked test event.",
            raw_reference="line:1", parser_name="test-fixture", parser_version="1.0",
            parsing_status="Parsed", confidence=1.0,
        ))
        row.analysis_status = "COMPLETED_WITH_WARNINGS"
        db.session.commit()
        row_id = row.id

    readiness = client.get(f"/investigations/{row_id}?tab=report").get_data(as_text=True)
    assert 'class="readiness-rows"' in readiness
    assert "Complete Human Review" in readiness
    assert "return_to=report" in readiness

    response = client.post(
        f"/investigations/{row_id}/review?next=report",
        data={
            "human_review_state": "SUPPORTED",
            "human_review_note": "The preserved source material supports the bounded assessment.",
        },
    )
    assert response.status_code == 302
    assert response.location.endswith("?tab=report")
    with app.app_context():
        row = db.session.get(ConnectedInvestigation, row_id)
        assert row.human_review_state == "SUPPORTED"
