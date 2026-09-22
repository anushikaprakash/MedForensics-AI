from datetime import datetime, timedelta, timezone

import pytest

from app.extensions import db
from app.models import Case, Evidence, NormalizedEvent, TimelineEntry, TimelineRun
from app.timeline.grouping import group_for, related_reason
from app.timeline.reconstruction import ordered_events, timestamp_status
from app.timeline.services import TimelineServiceError, build_timeline, generate_run_reference


def seed_case_events(app, include_missing=True):
    with app.app_context():
        case = Case(case_number="MF-2026-9001", title="Synthetic timeline", hospital_name="Meridian Care Hospital",
                    incident_type="Unauthorized Access", status="Open", priority="High")
        db.session.add(case); db.session.flush()
        evidence = Evidence(evidence_number="EV-2026-9001", case_id=case.id, original_filename="timeline.csv",
                            stored_filename="synthetic-timeline.csv", file_extension=".csv", mime_type="text/csv",
                            file_size=20, sha256_hash="a" * 64, evidence_type="Firewall Log",
                            source_system="Firewall", integrity_status="Verified")
        db.session.add(evidence); db.session.flush()
        base = datetime(2026, 8, 1, 10, 15, tzinfo=timezone.utc)
        specs = [
            ("EN-2026-900001", base, "Authentication", "Failed login", "High", "Confirmed"),
            ("EN-2026-900002", base, "Authentication", "Repeated login", "Medium", "No Timezone"),
            ("EN-2026-900003", base + timedelta(minutes=5), "EHR Access", "EHR records accessed", "High", "Estimated"),
        ]
        if include_missing: specs.append(("EN-2026-900004", None, "System", "Server unavailable", "Critical", "Parsed"))
        for number, timestamp, category, description, severity, parsing_status in specs:
            db.session.add(NormalizedEvent(event_number=number, case_id=case.id, evidence_id=evidence.id,
                event_timestamp=timestamp, source_type="Synthetic", source_system="Firewall",
                event_category=category, event_action=description, username="nurse_04", ip_address="10.20.30.40",
                severity=severity, description=description, raw_reference=f"fixture {number}",
                parser_name="Test Parser", parser_version="1.0", parsing_status=parsing_status, confidence=.8))
        db.session.commit()
        return case.id, evidence.id


def test_models_relationships_reference_and_deterministic_reconstruction(app):
    case_id, evidence_id = seed_case_events(app)
    with app.app_context():
        first = generate_run_reference(); second = generate_run_reference()
        assert first.startswith("TL-2026-") and first != second
        case = db.session.get(Case, case_id); run = build_timeline(case)
        assert run.case is case and run.is_current and len(run.entries) == 4
        assert [e.normalized_event.event_number for e in run.entries[:2]] == ["EN-2026-900001", "EN-2026-900002"]
        assert [e.timestamp_status for e in run.entries] == ["Confirmed", "No Timezone", "Estimated", "Missing"]
        assert run.entries[-1].displayed_timestamp is None
        assert all(e.normalized_event.evidence_id == evidence_id for e in run.entries)
        assert len({e.sequence_number for e in run.entries}) == 4
        assert group_for(run.entries[0].normalized_event) == "Authentication Activity"
        assert "username nurse_04" in run.entries[1].related_event_reason


def test_ordering_status_helpers_are_stable_and_explainable(app):
    case_id, _ = seed_case_events(app)
    with app.app_context():
        events = db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id == case_id)).all()
        ordered = ordered_events(list(reversed(events)))
        assert ordered[0].id < ordered[1].id and ordered[-1].event_timestamp is None
        assert timestamp_status(ordered[-1]) == "Missing"
        assert related_reason(ordered[1], [ordered[0]], 5).startswith("Related to event ID")


def test_build_is_post_only_rejects_empty_case_and_pages_work(app, client):
    with app.app_context():
        empty = Case(case_number="MF-2026-9010", title="Empty", hospital_name="Meridian Care Hospital",
                     incident_type="Other", status="Open", priority="Low")
        db.session.add(empty); db.session.commit(); empty_id = empty.id
    assert client.get(f"/cases/{empty_id}/timeline/build").status_code in (404, 405)
    response = client.post(f"/cases/{empty_id}/timeline/build", follow_redirects=True)
    assert b"Parse this case" in response.data
    case_id, _ = seed_case_events(app)
    response = client.post(f"/cases/{case_id}/timeline/build", follow_redirects=True)
    assert response.status_code == 200 and b"Chronological Events" in response.data and b"Events with Unresolved Time" in response.data
    with app.app_context():
        run = db.session.scalar(db.select(TimelineRun).where(TimelineRun.case_id == case_id)); entry_id = run.entries[0].id; run_id = run.id
    assert client.get(f"/cases/{case_id}/timeline/runs").status_code == 200
    assert client.get(f"/timeline/runs/{run_id}").status_code == 200
    assert client.get(f"/timeline/entries/{entry_id}").status_code == 200
    assert client.get("/timeline/entries/999999").status_code == 404


def test_search_all_filters_and_sorting(app, client):
    case_id, evidence_id = seed_case_events(app); client.post(f"/cases/{case_id}/timeline/build")
    queries = ({"search":"nurse_04"}, {"severity":"High"}, {"category":"Authentication"},
               {"source":"Firewall"}, {"evidence":str(evidence_id)}, {"importance":"Normal"},
               {"timestamp_status":"Missing"}, {"sort":"asc"}, {"sort":"desc"})
    for query in queries:
        assert client.get(f"/cases/{case_id}/timeline", query_string=query).status_code == 200
    response = client.get(f"/cases/{case_id}/timeline", query_string={"timestamp_status":"Missing"})
    assert b"Server unavailable" in response.data and b"Failed login" not in response.data


def test_bookmark_importance_note_validation_and_csv(app, client):
    case_id, _ = seed_case_events(app); client.post(f"/cases/{case_id}/timeline/build")
    with app.app_context(): entry_id = db.session.scalar(db.select(TimelineEntry.id))
    client.post(f"/timeline/entries/{entry_id}/bookmark")
    client.post(f"/timeline/entries/{entry_id}/importance", data={"importance":"Critical"})
    client.post(f"/timeline/entries/{entry_id}/note", data={"note":"  Synthetic investigator observation  "})
    with app.app_context():
        entry = db.session.get(TimelineEntry, entry_id)
        assert entry.is_bookmarked and entry.importance == "Critical"
        assert entry.investigator_note == "Synthetic investigator observation"
    client.post(f"/timeline/entries/{entry_id}/importance", data={"importance":"Invalid"})
    client.post(f"/timeline/entries/{entry_id}/note", data={"note":"x" * 2001})
    with app.app_context():
        entry = db.session.get(TimelineEntry, entry_id)
        assert entry.importance == "Critical" and entry.investigator_note == "Synthetic investigator observation"
    response = client.get(f"/cases/{case_id}/timeline/export.csv")
    assert response.status_code == 200 and b"Sequence,Timestamp,Timestamp Status,Event Number" in response.data
    assert b"synthetic-timeline.csv" not in response.data


def test_rebuild_keeps_history_annotations_and_failed_run_preserves_current(app, monkeypatch):
    case_id, _ = seed_case_events(app)
    with app.app_context():
        case = db.session.get(Case, case_id); first = build_timeline(case)
        first.entries[0].is_bookmarked = True; db.session.commit()
        second = build_timeline(case)
        assert second.id != first.id and second.is_current and not first.is_current
        assert second.entries[0].is_bookmarked
        assert db.session.scalar(db.select(db.func.count(TimelineRun.id))) == 2
        assert all(len(run.entries) == run.total_events for run in db.session.scalars(db.select(TimelineRun)).all())
        monkeypatch.setattr("app.timeline.services.ordered_events", lambda _events: (_ for _ in ()).throw(RuntimeError("synthetic")))
        with pytest.raises(TimelineServiceError): build_timeline(case)
        current = db.session.scalar(db.select(TimelineRun).where(TimelineRun.is_current.is_(True)))
        assert current.id == second.id and len(current.entries) == 4
        failed = db.session.scalar(db.select(TimelineRun).where(TimelineRun.status == "Failed"))
        assert failed and failed.error_summary and "synthetic" not in failed.error_summary
