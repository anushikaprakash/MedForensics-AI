import io
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

from app.cases.services import create_case
from app.evidence.services import evidence_path
from app.extensions import db
from app.models import Evidence, EvidenceAuditLog, NormalizedEvent, ParsingRun
from app.parsers.csv_parser import CSVParser
from app.parsers.json_parser import JSONParser
from app.parsers.log_parser import LogParser
from app.parsers.normalization import confidence_for, normalize_category, normalize_severity
from app.parsers.text_parser import TextParser
from app.parsers.timestamp_utils import parse_timestamp
from app.services.parsing_service import generate_event_number, parse_evidence, ParsingServiceError


SOURCE = SimpleNamespace(source_system="Synthetic Source")


def make_case(app):
    with app.app_context():
        case = create_case(title="Phase 5 Synthetic", hospital_name="Meridian Care Hospital (Synthetic)", incident_type="Ransomware", description=None, status="Open", priority="High", investigator_name="Parser Tester")
        db.session.commit(); return case.id


def upload(client, case_id, filename, content, mime, evidence_type="Other"):
    return client.post(f"/cases/{case_id}/evidence/upload", data={
        "evidence_file": (io.BytesIO(content), filename, mime), "evidence_type": evidence_type,
        "source_system": "Synthetic Source", "description": "Synthetic parser test",
        "uploaded_by": "Parser Tester", "notes": "No patient data",
    }, content_type="multipart/form-data", follow_redirects=True)


def first_evidence(app):
    with app.app_context(): return db.session.scalar(db.select(Evidence)).id


def test_normalized_event_and_parsing_run_models(app, client):
    case_id = make_case(app); upload(client, case_id, "a.txt", b"synthetic event", "text/plain")
    evidence_id = first_evidence(app)
    with app.app_context():
        event = NormalizedEvent(event_number="EN-2026-900001", case_id=case_id, evidence_id=evidence_id, description="Synthetic", raw_reference="TXT line 1", parser_name="Test", parser_version="1", confidence=.4)
        run = ParsingRun(evidence_id=evidence_id, parser_name="Test", parser_version="1")
        db.session.add_all([event, run]); db.session.commit()
        assert event.case.id == case_id and event.evidence.id == evidence_id
        assert run.evidence.id == evidence_id and run.status == "Running"


def test_event_number_generation_is_unique_and_durable(app):
    with app.app_context():
        a = generate_event_number(datetime(2033, 1, 1, tzinfo=timezone.utc)); b = generate_event_number(datetime(2033, 2, 1, tzinfo=timezone.utc)); db.session.commit()
        assert a == "EN-2033-000001" and b == "EN-2033-000002"


def test_csv_parser_valid_malformed_and_bom(tmp_path):
    good = tmp_path / "good.csv"; good.write_text("\ufefftimestamp,user,action,description\n2026-01-01T00:00:00Z,admin_test,login,Synthetic\n", encoding="utf-8")
    result = CSVParser().parse(SOURCE, good); assert result.parsed_records == 1 and result.events[0]["username"] == "admin_test"
    bad = tmp_path / "bad.csv"; bad.write_text("timestamp,user\n2026-01-01T00:00:00Z,admin,extra\n", encoding="utf-8")
    result = CSVParser().parse(SOURCE, bad); assert result.skipped_records == 1 and result.warnings


def test_json_parser_supported_shapes_and_malformed(tmp_path):
    shapes = [[{"timestamp":"2026-01-01T00:00:00Z","event":"login"}], {"events":[{"event":"login"}]}, {"event":"login"}]
    for index, data in enumerate(shapes):
        import json
        path = tmp_path / f"{index}.json"; path.write_text(json.dumps(data), encoding="utf-8")
        assert JSONParser().parse(SOURCE, path).parsed_records == 1
    broken = tmp_path / "broken.json"; broken.write_text("{bad", encoding="utf-8")
    result = JSONParser().parse(SOURCE, broken); assert result.errors and result.parsed_records == 0


def test_text_and_log_parsers_extract_lines_timestamps_and_key_values(tmp_path):
    txt = tmp_path / "notes.txt"; txt.write_text("Free synthetic description\n2026-01-01T00:00:00Z WARN user=admin_test ip=10.1.2.3 action=login\n", encoding="utf-8")
    result = TextParser().parse(SOURCE, txt); assert result.parsed_records == 2 and result.events[0]["confidence"] == .4 and result.events[1]["username"] == "admin_test" and result.events[1]["ip_address"] == "10.1.2.3"
    log = tmp_path / "events.log"; log.write_text("2026-01-01T00:00:00Z|ERROR|Firewall|Synthetic block\n2026-01-01T00:01:00Z INFO source=Monitor user=service_backup action=change\n", encoding="utf-8")
    result = LogParser().parse(SOURCE, log); assert result.parsed_records == 2 and result.events[0]["severity"] == "High" and result.events[1]["event_action"] == "change"


def test_timestamp_normalization_and_ambiguity():
    aware, warnings = parse_timestamp("2026-01-01T05:30:00+05:30"); assert aware.hour == 0 and aware.tzinfo == timezone.utc and not warnings
    naive, warnings = parse_timestamp("2026-01-01 00:00:00"); assert naive is not None and naive.tzinfo is None and warnings
    ambiguous, warnings = parse_timestamp("01-02-2026 03:04:05"); assert ambiguous is None and "ambiguous" in warnings[0]
    unix, _ = parse_timestamp("1767225600"); assert unix.tzinfo == timezone.utc


def test_severity_category_and_confidence_normalization():
    assert normalize_severity("warn") == "Medium" and normalize_severity("error") == "High" and normalize_severity("odd") == "Unknown"
    assert normalize_category("login") == "Authentication" and normalize_category("unknown") == "Other"
    now = datetime.now(timezone.utc)
    assert confidence_for(now, "description", 4) == 1.0
    assert confidence_for(now, "description", 1) == .8
    assert confidence_for(None, "description", 2) == .6
    assert confidence_for(None, "description", 0) == .4


def test_parse_route_post_only_and_success_creates_events_run_and_audit(app, client):
    case_id = make_case(app); upload(client, case_id, "events.csv", b"timestamp,user,action,description\n2026-01-01T00:00:00Z,admin_test,login,Synthetic\n", "text/csv")
    evidence_id = first_evidence(app)
    assert client.get(f"/evidence/{evidence_id}/parse").status_code in (404, 405)
    response = client.post(f"/evidence/{evidence_id}/parse", follow_redirects=True); assert b"Parsing completed" in response.data
    with app.app_context():
        event = db.session.scalar(db.select(NormalizedEvent)); run = db.session.scalar(db.select(ParsingRun))
        assert event.evidence_id == evidence_id and event.case_id == case_id and event.raw_reference == "CSV row 2"
        assert run.status in ("Completed", "Completed With Warnings") and run.parsed_records == 1
        actions = db.session.scalars(db.select(EvidenceAuditLog.action)).all(); assert "Parsing Started" in actions and "Parsing Completed" in actions


def test_parse_rejects_hash_mismatch_and_missing_file(app, client):
    case_id = make_case(app); upload(client, case_id, "events.txt", b"synthetic line", "text/plain")
    evidence_id = first_evidence(app)
    with app.app_context(): evidence_path(db.session.get(Evidence, evidence_id)).write_bytes(b"tampered")
    response = client.post(f"/evidence/{evidence_id}/parse", follow_redirects=True); assert b"hash does not match" in response.data
    with app.app_context():
        assert db.session.scalar(db.select(ParsingRun)).status == "Failed"; evidence_path(db.session.get(Evidence, evidence_id)).unlink()
    response = client.post(f"/evidence/{evidence_id}/parse", follow_redirects=True); assert b"missing" in response.data


def test_successful_reparse_replaces_events_and_failed_reparse_preserves_them(app, client):
    case_id = make_case(app); upload(client, case_id, "events.txt", b"2026-01-01T00:00:00Z first\n2026-01-01T00:01:00Z second", "text/plain")
    evidence_id = first_evidence(app); client.post(f"/evidence/{evidence_id}/parse")
    with app.app_context():
        item = db.session.get(Evidence, evidence_id); path = evidence_path(item); assert db.session.scalar(db.select(db.func.count(NormalizedEvent.id))) == 2
        path.write_bytes(b"changed")
    client.post(f"/evidence/{evidence_id}/parse")
    with app.app_context(): assert db.session.scalar(db.select(db.func.count(NormalizedEvent.id))) == 2
    with app.app_context():
        item = db.session.get(Evidence, evidence_id); path = evidence_path(item); path.write_bytes(b"2026-01-01T00:02:00Z replacement"); item.sha256_hash = __import__('hashlib').sha256(path.read_bytes()).hexdigest(); db.session.commit()
    client.post(f"/evidence/{evidence_id}/parse")
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(NormalizedEvent.id))) == 1
        assert db.session.scalar(db.select(db.func.count(ParsingRun.id))) == 3


def test_event_pages_search_filters_sort_and_history(app, client):
    case_id = make_case(app); upload(client, case_id, "events.csv", b"timestamp,user,ip,category,severity,source,description\n2026-01-02T00:00:00Z,admin_test,10.1.1.1,Network,error,Firewall,Newest synthetic\n2026-01-01T00:00:00Z,nurse_04,10.1.1.2,Authentication,warn,EHR Server,Oldest synthetic\n", "text/csv")
    evidence_id = first_evidence(app); client.post(f"/evidence/{evidence_id}/parse")
    assert client.get(f"/evidence/{evidence_id}/events").status_code == 200
    assert client.get(f"/cases/{case_id}/events").status_code == 200
    with app.app_context(): event_id = db.session.scalar(db.select(NormalizedEvent.id))
    assert client.get(f"/events/{event_id}").status_code == 200 and client.get("/events/999999").status_code == 404
    for query in ({"search":"admin_test"},{"severity":"High"},{"category":"Network"},{"source":"Firewall"},{"evidence":str(evidence_id)},{"sort":"asc"}):
        assert client.get(f"/cases/{case_id}/events", query_string=query).status_code == 200
    response = client.get(f"/cases/{case_id}/events", query_string={"search":"admin_test"}); assert b"Newest synthetic" in response.data and b"Oldest synthetic" not in response.data
    assert client.get(f"/evidence/{evidence_id}/parsing-runs").status_code == 200


def test_actual_samples_create_at_least_twenty_traceable_events(app, client):
    case_id = make_case(app)
    samples = (("firewall_log.csv","text/csv","Firewall Log"),("ehr_access_log.json","application/json","EHR Access Log"),("patient_monitor.log","text/plain","Medical Device Log"),("incident_notes.txt","text/plain","Incident Note"))
    for filename, mime, kind in samples:
        upload(client, case_id, filename, (Path("sample_data")/filename).read_bytes(), mime, kind)
    with app.app_context(): ids = db.session.scalars(db.select(Evidence.id)).all()
    for evidence_id in ids: client.post(f"/evidence/{evidence_id}/parse")
    with app.app_context():
        events = db.session.scalars(db.select(NormalizedEvent)).all()
        assert len(events) >= 20 and all(event.evidence_id and event.case_id and event.raw_reference for event in events)
