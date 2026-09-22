"""Final Phase 1 regressions; all writes use the temporary app fixture."""
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
import hashlib
import subprocess
import sys

import pytest
from werkzeug.datastructures import FileStorage

from app.cases.services import create_case
from app.extensions import db
from app.models import AIAnalysisRun, Case, CaseAssignment, DetectionRun, Evidence, SecurityAuditLog, User
from app.evidence.validators import EvidenceValidationError, validate_upload
from app.evidence.services import store_evidence_file
from app.security.audit import AuditPersistenceError, record_event

ROOT = Path(__file__).resolve().parents[1]


def make_case():
    case = create_case(title="Phase 1 synthetic case", hospital_name="Synthetic Hospital", incident_type="Other",
                       description="Synthetic regression only", status="Open", priority="Medium", investigator_name="Tester")
    db.session.commit()
    return case


@pytest.mark.parametrize("offset", [8190, 8191, 8192, 8193, 8194])
@pytest.mark.parametrize("character", ["é", "€", "🧪"])
def test_utf8_boundaries_preserve_original_hash(app, offset, character):
    raw = b"a" * offset + character.encode() + b"\n"
    upload = FileStorage(BytesIO(raw), filename="valid.txt", content_type="text/plain")
    metadata = validate_upload(upload, 10485760)
    assert upload.stream.tell() == 0 and upload.stream.read() == raw
    upload.stream.seek(0)
    evidence = store_evidence_file(make_case().id, upload, metadata, {"evidence_type": "Other", "uploaded_by": "Synthetic tester"})
    assert evidence.sha256_hash == hashlib.sha256(raw).hexdigest()


@pytest.mark.parametrize("raw", [b"x"*8191+b"\xc3", b"x"*8192+b"\xff", b"x"*8193+b"\x00", b"\xc0\xaf", b"x"*8194+b"\xed\xa0\x80"])
def test_invalid_utf8_or_binary_rejected_and_stream_rewound(raw):
    upload = FileStorage(BytesIO(raw), filename="invalid.txt", content_type="text/plain")
    with pytest.raises(EvidenceValidationError): validate_upload(upload, 10485760)
    assert upload.stream.tell() == 0 and upload.stream.read() == raw


def _request(client, method, path, **kw):
    # Fresh application context: do not share Flask-Login's g cache among users.
    with client.application.app_context():
        return getattr(client, method)(path, **kw)


def test_ai_status_and_run_scope_owner_member_admin_and_unassigned(app):
    ids = {}
    with app.app_context():
        for name in ("owner", "member", "unassigned"):
            user = User(username=name, display_name=name, role="Investigator", is_active=True)
            user.set_password("Synthetic Only 73! Harbor")
            db.session.add(user); db.session.flush(); ids[name] = user.id
        own, other = make_case(), make_case()
        db.session.add_all([CaseAssignment(case_id=own.id, user_id=ids[name], access_level=level)
                            for name, level in (("owner", "Owner"), ("member", "Contributor"))])
        runs = []
        for i, case in enumerate((own, other), 1):
            run = AIAnalysisRun(run_reference=f"AI-26-{i:04d}", case_id=case.id, task_type="Case Brief",
                                provider_name="FakeAIProvider", model_name="test-model", prompt_version="test",
                                source_snapshot_hash="a"*64, status="Completed")
            db.session.add(run); db.session.flush(); runs.append((run.id, run.run_reference))
        db.session.commit()
    for name in (*ids, "test-admin"):
        client = app.test_client()
        password = "Harbor Quartz 47! Beacon" if name == "test-admin" else "Synthetic Only 73! Harbor"
        assert _request(client, "post", "/login", data={"username":name,"password":password}).status_code == 302
        response = _request(client, "get", "/ai/status")
        if name == "unassigned":
            assert response.status_code == 404
            assert all(reference.encode() not in response.data for _, reference in runs)
        else:
            assert response.status_code == 200
            assert (runs[1][1] if name == "test-admin" else runs[0][1]).encode() in response.data
            assert b"Synthetic/test output" in response.data
            if name != "test-admin": assert runs[1][1].encode() not in response.data
        assert _request(client,"get",f"/ai/runs/{runs[1][0]}").status_code == (200 if name == "test-admin" else 404)
        assert _request(client,"get",f"/ai/runs/{runs[0][0]}").status_code == (404 if name == "unassigned" else 200)


def test_empty_detection_is_audited_rejected_not_success(client, app):
    case = make_case()
    assert client.post(f"/cases/{case.id}/detection/run").status_code == 302
    audit = db.session.scalar(db.select(SecurityAuditLog).where(SecurityAuditLog.action=="Detection execution").order_by(SecurityAuditLog.id.desc()))
    assert audit.outcome == "Rejected"
    assert db.session.scalar(db.select(db.func.count(DetectionRun.id))) == 0


def test_successful_detection_has_success_receipt(client,app):
    from app.demo import setup_demo
    case=setup_demo(db.session.scalar(db.select(User)),complete=True)["case"]
    assert client.post(f"/cases/{case.id}/detection/run").status_code==302
    audit=db.session.scalar(db.select(SecurityAuditLog).where(SecurityAuditLog.action=="Detection execution").order_by(SecurityAuditLog.id.desc()))
    assert audit.outcome=="Success"


def test_unexpected_detection_error_is_audited_failed(client,app,monkeypatch):
    case=make_case()
    app.config["PROPAGATE_EXCEPTIONS"]=False
    def fail(*args): raise RuntimeError("Synthetic internal failure")
    monkeypatch.setattr("app.detection.routes.run_detection",fail)
    assert client.post(f"/cases/{case.id}/detection/run").status_code==500
    audit=db.session.scalar(db.select(SecurityAuditLog).where(SecurityAuditLog.action=="Detection execution").order_by(SecurityAuditLog.id.desc()))
    assert audit.outcome=="Failed"


def test_finding_review_fails_closed_on_receipt_failure(client,app,monkeypatch):
    from app.demo import setup_demo
    from app.models import ForensicFinding
    setup_demo(db.session.scalar(db.select(User)),complete=True)
    finding=db.session.scalar(db.select(ForensicFinding)); fid=finding.id; old=finding.status
    monkeypatch.setattr("app.security.transactions._stage_receipt",_fail_receipt)
    response=client.post(f"/findings/{fid}/status",data={"status":"Under Review","reviewed_by":"Synthetic reviewer"})
    assert response.status_code==503
    assert db.session.get(ForensicFinding,fid).status==old


def _fail_receipt(*args): raise OSError("synthetic persistence failure")


def test_critical_upload_rolls_back_and_removes_only_new_file(app, monkeypatch):
    case_id = make_case().id
    raw=b"synthetic only"
    file=FileStorage(BytesIO(raw), filename="sample.txt", content_type="text/plain")
    metadata=validate_upload(file,10485760)
    monkeypatch.setattr("app.security.transactions._stage_receipt", _fail_receipt)
    with pytest.raises(AuditPersistenceError):
        store_evidence_file(case_id,file,metadata,{"evidence_type":"Other"})
    assert db.session.scalar(db.select(db.func.count(Evidence.id))) == 0
    assert not list(Path(app.config["UPLOAD_FOLDER"]).rglob("*.txt"))


def test_security_change_cannot_commit_without_receipt(app, monkeypatch):
    from app.admin.services import update_user
    user=db.session.scalar(db.select(User).where(User.username=="test-admin"))
    old=user.display_name
    monkeypatch.setattr("app.security.transactions._stage_receipt", _fail_receipt)
    with pytest.raises(AuditPersistenceError):
        update_user(user,{"display_name":"Changed","email":"","role":"Administrator","is_active":True},user)
    db.session.rollback()
    assert db.session.get(User,user.id).display_name==old


def test_optional_read_audit_failure_is_explicit_and_nonfatal(app, monkeypatch, caplog):
    monkeypatch.setattr("app.security.audit._next_reference", _fail_receipt)
    assert record_event("Read-only download", "Forensic Activity") is None
    assert "coverage is degraded" in caplog.text


def test_required_failure_not_swallowed_by_optional_audit(app, monkeypatch):
    user=db.session.scalar(db.select(User).where(User.username=="test-admin"))
    old=user.display_name; user.display_name="Unaudited"
    monkeypatch.setattr("app.security.transactions._stage_receipt", _fail_receipt)
    with pytest.raises(AuditPersistenceError): record_event("Security change", "Security")
    assert db.session.get(User,user.id).display_name==old


def test_legacy_launcher_refuses_to_start():
    result=subprocess.run([sys.executable,"-B",str(ROOT/"app.py")],capture_output=True,text=True,timeout=10)
    assert result.returncode != 0 and "Legacy app.py is retired" in result.stderr
    assert "debug=True" not in (ROOT/"app.py").read_text()


def _sequence():
    actions=[("FILE_ENUMERATION_INDICATOR","enumeration"),
             ("FILE_MODIFICATION_INDICATOR","mass-modification indicator"),
             ("FILE_MODIFICATION_INDICATOR","mass-modification indicator"),
             ("SECURITY_SERVICE_STATE_INDICATOR","security-service disruption"),
             ("AVAILABILITY_DEGRADATION_INDICATOR","availability degradation")]
    return [SimpleNamespace(id=i+1,case_id=1,hostname="workstation-A",source_system="source-A",username="actor-A",
                            event_timestamp=datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(seconds=i*20),
                            event_action=a,description=d,event_category="File Activity") for i,(a,d) in enumerate(actions)]


def test_correlated_ransomware_semantics_not_scenario_identity():
    from app.detection.rules.ransomware import RansomwareActivity
    result=RansomwareActivity().evaluate(_sequence())
    assert len(result)==1 and result[0].supporting_event_ids==[1,2,3,4,5]
    assert "does not establish encryption" in result[0].explanation


@pytest.mark.parametrize("alteration", ["bulk_only","different_host","different_actor","different_case","too_late","out_of_order","ordinary_writes"])
def test_ransomware_negative_controls(alteration):
    from app.detection.rules.ransomware import RansomwareActivity
    events=_sequence()
    if alteration=="bulk_only": events=events[:3]
    elif alteration=="different_host": events[-1].hostname="workstation-B"
    elif alteration=="different_actor": events[-1].username="actor-B"
    elif alteration=="different_case": events[-1].case_id=2
    elif alteration=="too_late": events[-1].event_timestamp+=timedelta(minutes=6)
    elif alteration=="out_of_order": events[-1].event_timestamp=events[0].event_timestamp
    elif alteration=="ordinary_writes":
        for event in events[1:3]: event.description="ordinary file write"
    assert not RansomwareActivity().evaluate(events)
