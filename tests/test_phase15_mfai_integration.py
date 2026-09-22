"""Phase 15 application wiring, authorization, presentation, and report tests."""

import json

from app.demo import setup_demo
from app.extensions import db
from app.mfai.services import analyze_event, reset_for_testing
from app.models import Claim, NormalizedEvent, ReportSectionRecord, SecurityAuditLog, User
from app.reports.services import create_configuration, generate_report, run_dir


def _admin():
    return db.session.scalar(db.select(User).where(User.username == "test-admin"))


def _demo(complete=True):
    return setup_demo(_admin(), complete=complete)["case"]


def test_flag_off_keeps_existing_event_page_unchanged(client, app):
    case = _demo()
    event = case.normalized_events[0]
    reset_for_testing()
    response = client.get(f"/events/{event.id}")
    assert response.status_code == 200
    assert b"MFAI-Core event analysis" not in response.data
    assert client.post(f"/events/{event.id}/mfai/analyze").status_code == 404
    assert "mfai_phase15_orchestrator" not in app.extensions


def test_enabled_event_ui_uses_real_phase14_adapter_and_safe_view(client, app):
    case = _demo()
    event = db.session.scalar(
        db.select(NormalizedEvent).where(
            NormalizedEvent.case_id == case.id,
            NormalizedEvent.event_category == "Authentication",
        ).order_by(NormalizedEvent.id.desc())
    )
    app.config["MFAI_ENABLED"] = True
    reset_for_testing()
    response = client.post(f"/events/{event.id}/mfai/analyze")
    text = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "MFAI-Core — AI assistance" in text
    assert "softmax score" in text and "not necessarily calibrated" in text
    assert "Supporting feature descriptions" in text
    assert "raw_attribution" not in text and "top_occlusion_effects" not in text
    assert "VERIFIED" in text
    actions = db.session.scalars(
        db.select(SecurityAuditLog.action).where(SecurityAuditLog.category == "MFAI Analysis")
    ).all()
    assert actions == ["MFAI analysis requested", "MFAI analysis completed"]


def test_missing_bundle_is_an_unavailable_card_not_application_error(client, app, tmp_path):
    case = _demo()
    event = case.normalized_events[0]
    app.config.update(MFAI_ENABLED=True, MFAI_BUNDLE_PATH=str(tmp_path / "missing"))
    reset_for_testing()
    response = client.post(f"/events/{event.id}/mfai/analyze")
    assert response.status_code == 200
    assert b"Analysis unavailable" in response.data
    assert b"BUNDLE_INTEGRITY_FAILURE" in response.data
    assert b"Traceback" not in response.data


def test_unauthenticated_mfai_request_uses_existing_security_hook(unauthenticated_client, app):
    case = _demo()
    app.config["MFAI_ENABLED"] = True
    response = unauthenticated_client.post(f"/events/{case.normalized_events[0].id}/mfai/analyze")
    assert response.status_code == 302 and "/login" in response.headers["Location"]


def test_mfai_report_section_is_optional_separate_and_non_mutating(app):
    case = _demo()
    app.config.update(MFAI_ENABLED=True, MFAI_REPORT_MAX_EVENTS=2)
    reset_for_testing()
    before = {
        "events": [(x.id, x.description, x.severity) for x in case.normalized_events],
        "findings": [(x.id, x.status, x.confidence) for run in case.detection_runs for x in run.findings],
        "claims": [(x.id, x.status, x.claim_text) for x in db.session.scalars(db.select(Claim).where(Claim.case_id == case.id)).all()],
    }
    config = create_configuration(case, {
        "report_title": "Phase 15 MFAI Integration Report",
        "report_type": "Full Forensic Investigation Report",
        "purpose": "Synthetic Phase 15 validation",
        "prepared_by": "Test Administrator",
        "include_mfai_assistance": True,
        "include_ai_assistance": False,
    })
    report = generate_report(case, config)
    document = json.loads((run_dir(report) / "report.json").read_text(encoding="utf-8"))
    section = next(x for x in document["sections"] if x["key"] == "mfai_assistance")
    assert "Not a Verified Finding" in section["title"]
    assert len(section["data"]) == 2
    serialized = json.dumps(section)
    assert "raw_attribution" not in serialized and "scores" not in serialized
    assert not any(x["key"] == "ai_assistance" for x in document["sections"])
    record = db.session.scalar(db.select(ReportSectionRecord).where(
        ReportSectionRecord.report_run_id == report.id,
        ReportSectionRecord.section_key == "mfai_assistance",
    ))
    assert record.status == "Included" and record.record_count == 2
    after = {
        "events": [(x.id, x.description, x.severity) for x in case.normalized_events],
        "findings": [(x.id, x.status, x.confidence) for run in case.detection_runs for x in run.findings],
        "claims": [(x.id, x.status, x.claim_text) for x in db.session.scalars(db.select(Claim).where(Claim.case_id == case.id)).all()],
    }
    assert after == before


def test_complete_meridian_path_reaches_mfai_after_hash_parse_timeline_detection(app):
    case = _demo()
    app.config["MFAI_ENABLED"] = True
    reset_for_testing()
    assert case.evidence_items and all(item.sha256_hash for item in case.evidence_items)
    assert case.normalized_events
    assert any(run.is_current for run in case.timeline_runs)
    assert any(run.is_current for run in case.detection_runs)
    event = db.session.scalar(
        db.select(NormalizedEvent).where(
            NormalizedEvent.case_id == case.id,
            NormalizedEvent.event_action == "config_change",
        )
    )
    result = analyze_event(event, prediction_time="2026-08-19T12:00:00.000Z")
    assert result["mfai"]["available"] is True
    assert result["event_reference"] == event.event_number
    assert result["mfai"]["integrity_status"] == "VERIFIED"
