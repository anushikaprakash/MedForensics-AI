"""Acceptance coverage for the final connected-application investigation workspace."""

from io import BytesIO
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from app.extensions import db
from app.interoperability.meridian_package import SOURCE_ENVIRONMENT, manifest_digest
from app.models import ConnectedInvestigation, Evidence, MFAIAnalysisRun, MFAISequenceRun, NormalizedEvent, User


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "sample_data" / "phase3_forensic_tools"


def _package():
    events = {"events": [
        {"timestamp": f"2026-09-27T10:00:{index:02d}+00:00", "source_system": "Meridian IAM",
         "event_category": "Authentication", "event_action": "AUTH_FAILURE" if index < 6 else "AUTH_SUCCESS",
         "username": "USER-SYN-001", "ip_address": "10.10.20.50", "hostname": "WS-SYN-001",
         "severity": "High", "description": "Synthetic authentication observable"}
        for index in range(1, 7)
    ]}
    contents = {
        "authentication_SIM-2026-9999.json": json.dumps(events).encode() + b"\n",
        "synthetic_network.pcap": (FIXTURES / "synthetic_network.pcap").read_bytes(),
        "synthetic_metadata.png": (FIXTURES / "synthetic_metadata.png").read_bytes(),
        "yara_marker.txt": (FIXTURES / "yara_marker.txt").read_bytes(),
        "autopsy_logical_files.zip": b"PK\x05\x06" + b"\x00" * 18,
    }
    specs = (
        ("AUTH", "authentication_SIM-2026-9999.json", "JSON", "authentication", 6),
        ("PCAP", "synthetic_network.pcap", "PCAP", "firewall_network", 1),
        ("META", "synthetic_metadata.png", "PNG", "file_activity", 1),
        ("YARA", "yara_marker.txt", "TXT", "file_activity", 1),
        ("AUTOPSY", "autopsy_logical_files.zip", "ZIP", "file_activity", 1),
    )
    manifest = {
        "package_schema_version": "1.0", "package_id": "MERIDIAN-PKG-SIM-2026-9999",
        "source_environment": SOURCE_ENVIRONMENT, "source_environment_version": "test",
        "source_run_reference": "SIM-2026-9999", "synthetic": True,
        "generator_version": "connected-test-v1",
        "artifacts": [{"artifact_id": f"ART-SIM-2026-9999-{key}", "filename": filename,
                       "format": format_name, "source_category": category,
                       "record_count": count, "sha256": hashlib.sha256(contents[filename]).hexdigest()}
                      for key, filename, format_name, category, count in specs],
    }
    manifest["manifest_sha256"] = manifest_digest(manifest)
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for filename, content in contents.items():
            archive.writestr(filename, content)
        archive.writestr("evidence_manifest.json", json.dumps(manifest))
    return output.getvalue()


class FakeConnector:
    def health(self):
        return {"status": "ok", "provider": "meridian", "synthetic": True}

    def evidence_package(self):
        return _package(), "SIM-2026-9999-connected-evidence.zip", "SIM-2026-9999"


def test_start_form_requires_authorization_and_records_url_only_limit(client, app):
    start = client.get("/investigations/start")
    assert b"Connection capability" in start.data
    assert b"Create Manual Case" in start.data
    response = client.post("/investigations/start", data={
        "investigation_title": "Authorized portal review", "application_name": "Clinical Portal",
        "application_url": "https://clinical.example.test", "connection_type": "URL_ONLY_LIMITED",
    })
    assert response.status_code == 200
    assert b"Authorization confirmation is required" in response.data
    response = client.post("/investigations/start", data={
        "investigation_title": "Authorized portal review", "application_name": "Clinical Portal",
        "application_url": "https://clinical.example.test", "connection_type": "URL_ONLY_LIMITED",
        "authorization_confirmed": "y",
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b"LIMITED FORENSIC ACCESS" in response.data
    assert b"Attach Authorized Evidence" in response.data
    with app.app_context():
        row = db.session.scalar(db.select(ConnectedInvestigation))
        assert row.authorization_confirmed and row.connection_status == "LIMITED"


def test_connected_workflow_persists_evidence_ai_tools_review_and_report(app, client, monkeypatch):
    from app.investigation import connected as service
    from app.mfai.history import RELEASE
    app.config.update(MFAI_ENABLED=True, MFAI_MODEL_VERSION="v3", MFAI_BUNDLE_PATH=str(RELEASE),
                      MERIDIAN_BASE_URL="http://127.0.0.1:5088",
                      MERIDIAN_MONITORING_TOKEN="test-token-with-at-least-32-characters")
    monkeypatch.setattr(service, "_collector", lambda investigation: FakeConnector())
    with app.app_context():
        actor = db.session.scalar(db.select(User).where(User.username == "test-admin"))
        row = service.create_connected_investigation({
            "investigation_title": "Meridian authentication investigation",
            "application_name": "Meridian Digital Hospital",
            "application_url": "http://127.0.0.1:5088",
            "connection_type": "CONNECTED_APPLICATION",
        }, actor)
        result = service.analyze_application(row, actor)
        assert result["status"] in {"COMPLETED", "COMPLETED_WITH_WARNINGS"}
        assert len(result["evidence_ids"]) == 5 and result["mfai_completed"] >= 6
        assert result["sequence"]["sequence_count"] == 1
        sequence = db.session.scalar(db.select(MFAISequenceRun).where(MFAISequenceRun.case_id == row.case_id))
        assert sequence.model_hash == "efd44b2beef7f0cb525a33f3d4e556d136e9fdccc03aec79ce5c3e8038a88b62"
        sequence_context = json.loads(sequence.entities_json)
        assert sequence_context["correlation_window_minutes"] == 10
        assert sequence_context["maximum_events"] == 32
        assert sequence_context["feature_count"] == 39
        assert len(json.loads(sequence.class_scores_json)) == 7
        assert all(item.integrity_status == "Verified" for item in db.session.scalars(
            db.select(Evidence).where(Evidence.case_id == row.case_id)).all())
        assert result["tools"]["tshark"]["status"] == "COMPLETED"
        assert result["tools"]["yara"]["status"] == "COMPLETED"
        assert result["tools"]["exiftool"]["status"] == "COMPLETED"
        assert result["tools"]["autopsy"]["status"] == "DESKTOP REVIEW REQUIRED"
        assert result["tools"]["volatility3"]["status"] == "NEEDS EVIDENCE"
        service.save_review(row, "SUPPORTED", "Persisted synthetic evidence supports the bounded assessment.", actor)
        db.session.refresh(sequence)
        assert sequence.review_state == "SUPPORTED" and sequence.reviewer_snapshot == actor.username
        event_reviews = db.session.scalars(db.select(MFAIAnalysisRun).where(
            MFAIAnalysisRun.case_id == row.case_id,
            MFAIAnalysisRun.status == "Completed",
        )).all()
        assert event_reviews and all(run.review_state == "SUPPORTED" for run in event_reviews)
        assert all(run.reviewer_snapshot == actor.username and run.reviewed_at for run in event_reviews)
        app.config["MFAI_ENABLED"] = False
        report = service.generate_final_report(row, actor)
        app.config["MFAI_ENABLED"] = True
        assert report.pdf_integrity_status == "Verified" and len(report.pdf_sha256_hash) == 64
        from app.reports.services import run_dir
        pdf_path = run_dir(report) / "report.pdf"
        assert pdf_path.read_bytes().startswith(b"%PDF") and report.total_pages > 0
        payload = json.loads((run_dir(report) / "report.json").read_text(encoding="utf-8"))
        mfai_section = next(item for item in payload["sections"] if item["key"] == "mfai_assistance")
        assert mfai_section["data"][0]["mfai"]["class_scores"]
        appendices = next(item for item in payload["sections"] if item["key"] == "appendices")
        assert appendices["data"]["mfai_sequence_analysis"][0]["run"] == sequence.run_reference
        db.session.refresh(row)
        assert row.report_run_id == report.id and row.human_review_state == "SUPPORTED"
        report_workspace = client.get(f"/investigations/{row.id}?tab=report").get_data(as_text=True)
        ai_workspace = client.get(f"/investigations/{row.id}?tab=ai").get_data(as_text=True)
        for expected in (
            row.investigation_reference, row.case.case_number, report.run_reference, "VERIFIED",
        ):
            assert expected in report_workspace
        assert "Model version" in ai_workspace and ">3.0.0<" in ai_workspace
        forensic_workspace = client.get(f"/investigations/{row.id}?tab=forensics").get_data(as_text=True)
        for status in ("COMPLETED", "DESKTOP REVIEW REQUIRED", "NEEDS EVIDENCE", "READY"):
            assert status in forensic_workspace


def test_connected_workspace_uses_sidebar_navigation_without_numbered_tab_bar(client, app):
    client.post("/investigations/start", data={
        "investigation_title": "Authorized portal review", "application_name": "Clinical Portal",
        "application_url": "https://clinical.example.test", "connection_type": "URL_ONLY_LIMITED",
        "authorization_confirmed": "y",
    })
    with app.app_context():
        row = db.session.scalar(db.select(ConnectedInvestigation))
        row_id = row.id
    html = client.get(f"/investigations/{row_id}").get_data(as_text=True)
    assert 'class="connected-tabs"' not in html
    for label in ("1. Overview", "2. Evidence &amp; Timeline", "3. AI Analysis", "4. Forensic Analysis", "5. Final Report"):
        assert label not in html
    assert "Analyze Preserved Evidence" in html
    assert 'aria-label="Case Workspace"' not in html


def test_current_investigation_preserves_requested_workspace_tab(client, app):
    client.post("/investigations/start", data={
        "investigation_title": "Authorized portal review", "application_name": "Clinical Portal",
        "application_url": "https://clinical.example.test", "connection_type": "URL_ONLY_LIMITED",
        "authorization_confirmed": "y",
    })
    response = client.get("/investigations/current?tab=forensics")
    assert response.status_code == 302
    assert response.location.endswith("?tab=forensics")


def test_url_only_investigation_analyzes_only_supplied_authorized_evidence(client, app):
    client.post("/investigations/start", data={
        "investigation_title": "Authorized supplied evidence review",
        "application_name": "Clinical Portal",
        "application_url": "https://clinical.example.test",
        "connection_type": "URL_ONLY_LIMITED",
        "authorization_confirmed": "y",
    })
    with app.app_context():
        row = db.session.scalar(db.select(ConnectedInvestigation))
        investigation_id, case_id = row.id, row.case_id
    payload = json.dumps({"events": [{
        "timestamp": "2026-09-27T10:00:00+00:00",
        "source_system": "Authorized supplied log",
        "event_category": "Authentication",
        "event_action": "AUTH_FAILURE",
        "username": "USER-SYN-LIMITED",
        "severity": "Medium",
        "description": "Synthetic investigator-supplied authentication observable",
    }]}).encode()
    upload = client.post(f"/cases/{case_id}/evidence/upload", data={
        "evidence_file": (BytesIO(payload), "authorized-events.json"),
        "evidence_type": "Hospital Server Log",
        "source_system": "Authorized supplied log",
        "uploaded_by": "Test investigator",
    }, content_type="multipart/form-data")
    assert upload.status_code == 302
    result = client.post(f"/investigations/{investigation_id}/analyze", follow_redirects=True)
    assert result.status_code == 200
    assert b"investigator-supplied evidence analyzed" in result.data
    with app.app_context():
        row = db.session.get(ConnectedInvestigation, investigation_id)
        assert row.connection_status == "LIMITED"
        assert row.analysis_status == "COMPLETED_WITH_WARNINGS"
        assert db.session.scalar(db.select(db.func.count(NormalizedEvent.id)).where(
            NormalizedEvent.case_id == case_id)) == 1
        assert "no private application access was claimed" in row.assessment_text
